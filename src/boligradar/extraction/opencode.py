"""Asks a model through opencode, which can use many providers and models on this computer.

opencode has no option for the form of an answer, so we check each answer here. It always stores the session,
so we delete it after each run.
"""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
import tempfile
import time
from collections.abc import Iterator, Mapping
from contextlib import closing
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator

from boligradar.extraction.harness import (
    Account,
    Draft,
    Fault,
    HarnessError,
    Json,
    Question,
    Reply,
    Report,
    StillWorking,
    ToolAnswer,
    ToolUse,
    ignore,
)
from boligradar.extraction.program import entry_of, environment, lines_of, output_of

_AGENT = "boligradar"
_MOST_TRIES = 3  # the first, and two more when the answer does not have the right form
_VARIABLE = re.compile(r"\{env:(\w+)\}")
_COMMENT = re.compile(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', re.DOTALL)
_LAST_COMMA = re.compile(r'("(?:\\.|[^"\\])*")|,(?=\s*[}\]])')


class OpenCode:
    name = "opencode"

    def __init__(self, provider: str, config_folder: Path | None = None, program: str = "opencode") -> None:
        """Only this provider gets data. A model of another one is refused.

        `config_folder` can hold an `opencode.json` or `opencode.jsonc` that describes own
        providers, such as one on this computer. Nothing else in it counts.
        """
        self._provider = provider
        self._own = config_folder
        self._program = program
        self._left: list[str] = []  # sessions that are still to delete

    def account(self) -> Account:
        """The sign-in that gets the data, or the server when the user describes an own one."""
        described = [
            group[self._provider] for group in self._own_providers().values() if self._provider in group
        ]
        for one in described:
            if server := _server_of(one):  # It decides where the data goes, whatever the sign-in is.
                return Account(self._provider, f"{server}, described in your settings")
        if label := self._sign_in():
            return Account(self._provider, label)
        return Account(self._provider, "described in your settings" if described else "no stored sign-in")

    def models(self) -> tuple[str, ...]:
        lines = [line.strip() for line in self._said("models").splitlines()]
        return tuple(line for line in lines if line.startswith(f"{self._provider}/"))

    def providers(self) -> list[str]:
        """Each provider with a stored sign-in, and each that the user describes. Raises HarnessError.

        opencode also has free models that need no sign-in. They are left out, because nobody chose them.
        """
        try:
            signed_in = [str(one["id"]) for one in self._integrations() if one["connections"]]
        except (KeyError, TypeError) as error:
            raise _unreadable() from error
        described = [name for group in self._own_providers().values() for name in group]
        return list(dict.fromkeys([*described, *signed_in]))

    def _said(self, *words: str) -> str:
        """What opencode answers to a command that sends nothing to a model."""
        with tempfile.TemporaryDirectory() as folder:
            command = [self._program, *words, "--standalone"]
            return output_of(command, Path(folder), self._environment(Path(folder), {}), timeout=30)[0]

    def _integrations(self) -> list[Json]:
        text = self._said("auth", "list", "--format", "json")
        try:
            found = json.loads(text[text.index("[") :])
        except ValueError as error:
            raise _unreadable() from error
        return found if isinstance(found, list) else []

    def _sign_in(self) -> str | None:
        """The name of the stored sign-in of the provider. Raises HarnessError when we cannot tell which."""
        try:
            found = [
                sign_in
                for one in self._integrations()
                if _plain(self._provider) in (_plain(one["name"]), _plain(one["id"]))
                for sign_in in one["connections"]
            ]
            active = [one for one in found if one.get("active") is True] or found
            labels = [str(one["label"]) for one in active]
        except (KeyError, TypeError, AttributeError) as error:
            raise _unreadable() from error
        if len(labels) > 1:
            raise HarnessError(
                Fault.FAILED,
                f"There are {len(labels)} accounts of {self._provider}, but no active one. "
                "Remove the others with `opencode auth logout` in a terminal.",
            )
        return labels[0] if labels else None

    def run(self, question: Question, model: str, timeout: float = 120, report: Report = ignore) -> Reply:
        """`question.effort` does not count here: opencode sets the reasoning by a variant of the model, as in
        `provider/model#high`, and each model has variants of its own. The user chooses one with the model.
        """
        if model.partition("/")[0] != self._provider:
            raise HarnessError(
                Fault.FAILED, f"The model {model} is not of the provider {self._provider}, which you allowed."
            )
        started, cost = time.monotonic(), Decimal(0)
        end = started + timeout
        checker = Draft202012Validator(question.schema)
        prompt = (
            f"{question.prompt}\n\nAnswer with one JSON object and nothing else. It must fit this schema:\n"
            f"{json.dumps(question.schema, ensure_ascii=False)}"
        )
        again = ""
        for _ in range(_MOST_TRIES):
            text, more = self._ask(question, prompt + again, model, end - time.monotonic(), report)
            cost += more
            answer = _object_in(text)
            if answer is None:
                problem = "it is no JSON object"
            elif fault := next(checker.iter_errors(answer), None):
                problem = fault.message[:500]
            else:
                return Reply(answer, model, time.monotonic() - started, cost)
            again = (
                f"\n\nYou answered this before:\n{text[:4_000]}\n\n"
                f"It does not fit the schema: {problem}\nAnswer again, with the right form."
            )
        raise HarnessError(Fault.BAD_REPLY, "The model gave no answer in the form that we asked for.")

    def _ask(
        self, question: Question, prompt: str, model: str, timeout: float, report: Report
    ) -> tuple[str, Decimal]:
        """One session: the text of the answer, and what it cost."""
        session = f"ses_boligradar{secrets.token_hex(12)}"
        with tempfile.TemporaryDirectory() as folder:  # So it finds no project and no instructions.
            files = []
            for number, picture in enumerate(question.pictures, start=1):
                file = Path(folder) / f"picture-{number}.{picture.media_type.rpartition('/')[2]}"
                file.write_bytes(picture.data)
                files += ["--file", str(file)]
            if files:
                prompt = f"The pictures are attached in their order, and picture 1 is the first.\n\n{prompt}"
            env = self._environment(Path(folder), _settings(question))
            command = [
                self._program,
                "run",
                "--standalone",  # The background service would use the settings of the user.
                *("--title", "boligradar"),  # Without it, opencode sends the prompt twice.
                *("--format", "json"),
                *("--agent", _AGENT),
                *("--session", session),
                *("--model", model),
                *files,
            ]
            try:
                with closing(lines_of(command, prompt, Path(folder), env, timeout)) as lines:
                    return _follow(lines, report)
            finally:
                self._delete([*self._left, session], Path(folder), env)

    def _delete(self, sessions: list[str], folder: Path, env: Mapping[str, str]) -> None:
        """Delete these sessions, which hold what we sent. What fails twice waits for the next call."""
        self._left = [
            one for one in sessions if not any(self._is_deleted(one, folder, env) for _ in range(2))
        ]
        for one in self._left:
            logging.getLogger(__name__).warning(
                "opencode did not delete the session %s. Run `opencode session delete %s`.", one, one
            )

    def _is_deleted(self, session: str, folder: Path, env: Mapping[str, str]) -> bool:
        try:
            command = [self._program, "session", "delete", session, "--standalone"]
            said, code = output_of(command, folder, env, timeout=30)
        except HarnessError:
            return False
        return code == 0 or "not found" in said.casefold()  # A run that failed early made no session.

    def _environment(self, folder: Path, settings: Json) -> dict[str, str]:
        """Own settings in place of those of the user. The sign-ins are elsewhere, so they stay."""
        own = folder / "settings" / "opencode"
        own.mkdir(parents=True, exist_ok=True)
        described = json.dumps(self._own_providers())
        (own / "opencode.json").write_text(json.dumps(settings | json.loads(described)), encoding="utf-8")
        # A key can stand in a variable. Only those that the description of the providers names travel.
        named = {name: os.environ[name] for name in _VARIABLE.findall(described) if name in os.environ}
        return environment(XDG_CONFIG_HOME=str(own.parent), OPENCODE_DISABLE_CLAUDE_CODE="1", **named)

    def _own_providers(self) -> Json:
        if self._own is None:
            return {}
        files = [self._own / "opencode.jsonc", self._own / "opencode.json"]
        try:
            text = next(one for one in files if one.exists()).read_text(encoding="utf-8")
            described = json.loads(_without_comments(text))
        except (OSError, ValueError, StopIteration) as error:
            raise HarnessError(
                Fault.FAILED, f"We cannot read the providers in opencode.json in {self._own}."
            ) from error
        return {key: described[key] for key in ("provider", "providers") if key in described}


def _settings(question: Question) -> Json:
    """No tools but ours, and nothing that leaves the computer besides the question."""
    rules = [{"action": "*", "resource": "*", "effect": "deny"}]
    settings: Json = {"share": "disabled", "autoupdate": False, "snapshots": False}
    if server := question.tools:
        rules += [
            {"action": f"{server.name}_{tool}", "resource": "*", "effect": "allow"} for tool in server.tools
        ]
        settings["mcp"] = {"servers": {server.name: {"type": "local", "command": list(server.command)}}}
    agent = {"mode": "primary", "system": question.system, "permissions": rules}
    return settings | {"permissions": rules, "agents": {_AGENT: agent}}


def _follow(lines: Iterator[str | None], report: Report) -> tuple[str, Decimal]:
    """The text after the last use of a tool, and the cost."""
    texts: list[str] = []
    cost, is_finished = Decimal(0), False
    for line in lines:
        entry = entry_of(line) or {}
        part = entry.get("part", {})
        match entry.get("type"):
            case "tool_use":
                texts.clear()
                state, tool = part.get("state", {}), str(part.get("tool", "")).partition("_")[2]
                report(ToolUse(tool, state.get("input") or {}))
                if state.get("status") == "completed":
                    report(ToolAnswer(tool, str(state.get("output", ""))))
            case "text":
                texts.append(str(part.get("text", "")))
                report(Draft("".join(texts)))
            case "step_finish":
                cost += Decimal(str(part.get("cost") or 0))
                is_finished = part.get("reason") != "tool-calls"
            case "error":
                raise _fault(entry.get("error", {}))
        report(StillWorking())
    if not is_finished:
        raise HarnessError(Fault.FAILED, "opencode stopped with a fault.")
    return "".join(texts), cost


def _unreadable() -> HarnessError:
    return HarnessError(Fault.FAILED, "We cannot read which account opencode uses.")


def _object_in(text: str) -> Json | None:
    """The JSON object in an answer, also when the model writes words or a frame around it."""
    try:
        found = json.loads(text[text.index("{") : text.rindex("}") + 1])
    except ValueError:
        return None
    return found if isinstance(found, dict) else None


def _fault(error: Mapping[str, object]) -> HarnessError:
    """The words of the provider stay out, because they can hold the name of the account."""
    status, kind = error.get("status"), str(error.get("type", ""))
    if status == 429 or "limit" in kind:
        wait = error.get("retryAfterMs")
        until = datetime.now(UTC) + timedelta(milliseconds=wait) if isinstance(wait, int) else None
        return HarnessError(Fault.LIMIT_REACHED, "The limit of the provider is reached.", until)
    if status in (401, 403) or "auth" in kind:
        return HarnessError(
            Fault.SIGNED_OUT,
            "The provider does not accept the sign-in. Run `opencode auth login` in a terminal.",
        )
    return HarnessError(Fault.FAILED, "opencode stopped with a fault.")


def _without_comments(text: str) -> str:
    """JSON from the wider form that opencode reads, which has comments and a comma after the last entry."""
    for pattern in (_COMMENT, _LAST_COMMA):
        text = pattern.sub(lambda found: found[1] or "", text)
    return text


def _server_of(described: Json) -> str | None:
    """The host in the `baseURL` of an own provider, with the port. None when it has no such address."""
    for part in (described.get("settings"), described.get("options"), described):
        address = part.get("baseURL") if isinstance(part, dict) else None
        if isinstance(address, str):
            address = _VARIABLE.sub(lambda found: os.environ.get(found[1], ""), address)
            return urlsplit(address).netloc.rpartition("@")[2] or "an address that we cannot read"
    return None


def _plain(name: str) -> str:
    """ "GitHub Copilot" and "github-copilot" are the same provider."""
    return re.sub(r"[^a-z0-9]", "", name.casefold())
