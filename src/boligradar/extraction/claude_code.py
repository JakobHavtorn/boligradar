"""Asks a model of Anthropic through Claude Code, with the sign-in that this program has."""

from __future__ import annotations

import base64
import json
import re
import tempfile
import time
from collections.abc import Iterator
from contextlib import closing
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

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
    ToolServer,
    ToolUse,
    ignore,
)
from boligradar.extraction.program import entry_of, environment, lines_of

_PROVIDERS = {"firstParty": "Anthropic", "bedrock": "Amazon Bedrock", "vertex": "Google Vertex AI"}
# Claude Code has no command that lists them. The settings can name another one.
_MODELS = ("claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5", "claude-fable-5-2")
_ANSWER = "StructuredOutput"  # the tool with which the model gives an answer that fits a schema
_SIGNED_OUT = re.compile(r"/login|not logged in|authentication|unauthorized|\b401\b", re.IGNORECASE)
_LIMIT = re.compile(r"usage limit|rate limit|hit your .*limit|\b429\b", re.IGNORECASE)


class ClaudeCode:
    name = "claude-code"

    def __init__(self, config_folder: Path | None = None, program: str = "claude") -> None:
        """`config_folder` holds the sign-in. None is the folder that the program uses by itself."""
        self._env = environment(**({"CLAUDE_CONFIG_DIR": str(config_folder)} if config_folder else {}))
        self._program = program

    def account(self) -> Account:
        with tempfile.TemporaryDirectory() as empty:
            command = [self._program, "auth", "status"]
            text = "".join(line or "" for line in lines_of(command, "", Path(empty), self._env, timeout=20))
        try:
            state = json.loads(text)
        except ValueError as error:
            raise HarnessError(Fault.FAILED, "Claude Code does not say which account it uses.") from error
        if not state.get("loggedIn"):
            raise _signed_out()
        provider = state.get("apiProvider", "")
        name = state.get("email") or state.get("orgName") or state.get("authMethod") or "unknown"
        return Account(_PROVIDERS.get(provider, provider or "Anthropic"), name)

    def models(self) -> tuple[str, ...]:
        return _MODELS

    def run(self, question: Question, model: str, timeout: float = 120, report: Report = ignore) -> Reply:
        started = time.monotonic()
        with tempfile.TemporaryDirectory() as empty:  # So it finds no project and no instructions.
            command = [self._program, *_arguments(question, model)]
            # When `report` raises, because the user stops the answer, the program must end now.
            with closing(lines_of(command, _message(question), Path(empty), self._env, timeout)) as lines:
                result = _follow(lines, report)
        answer = result.get("structured_output")
        if not isinstance(answer, dict):
            raise HarnessError(Fault.BAD_REPLY, "The model gave no answer in the form that we asked for.")
        cost = result.get("total_cost_usd")
        return Reply(answer, model, time.monotonic() - started, None if cost is None else Decimal(str(cost)))


def _arguments(question: Question, model: str) -> list[str]:
    """No tools of its own, no instructions, plugins or servers of the user, and no stored session."""
    arguments = [
        "-p",
        "--restricted",
        "--strict-mcp-config",
        "--no-session-persistence",
        "--verbose",
        "--include-partial-messages",
        *("--model", model),
        *("--tools", ""),
        *("--setting-sources", ""),
        *("--input-format", "stream-json"),
        *("--output-format", "stream-json"),
        *("--system-prompt", question.system),
        *("--json-schema", json.dumps(question.schema)),
    ]
    if question.effort:
        arguments += ["--effort", question.effort]
    if server := question.tools:
        program, *rest = server.command
        servers = {"mcpServers": {server.name: {"command": program, "args": rest}}}
        arguments += ["--mcp-config", json.dumps(servers), "--allowedTools", ",".join(_names(server))]
    return arguments


def _names(server: ToolServer) -> list[str]:
    return [f"mcp__{server.name}__{tool}" for tool in server.tools]


def _message(question: Question) -> str:
    pictures: list[Json] = []
    for number, picture in enumerate(question.pictures, start=1):
        pictures.append({"type": "text", "text": f"Picture {number}:"})
        pictures.append(
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": picture.media_type,
                    "data": base64.b64encode(picture.data).decode(),
                },
            }
        )
    content = [{"type": "text", "text": question.prompt}, *pictures]
    return (
        json.dumps({"type": "user", "message": {"role": "user", "content": content}}, ensure_ascii=False)
        + "\n"
    )


def _follow(lines: Iterator[str | None], report: Report) -> Json:
    """The result that the program writes last. Raises HarnessError when it is a fault."""
    draft, is_answer, until, said = "", False, None, ""
    calls: dict[str, str] = {}  # the tool of each call
    for line in lines:
        entry = entry_of(line)
        if entry is None:
            said = (said + (line or ""))[-2_000:]
            report(StillWorking())
            continue
        match entry.get("type"):
            case "stream_event":
                event = entry.get("event", {})
                block, delta = event.get("content_block", {}), event.get("delta", {})
                if event.get("type") == "content_block_start":
                    draft, is_answer = "", block.get("name") == _ANSWER
                elif is_answer and delta.get("type") == "input_json_delta":
                    draft += delta.get("partial_json", "")
                    report(Draft(draft))
            case "assistant":
                for call, tool, arguments in _tools_used(entry):
                    calls[call] = tool
                    report(ToolUse(tool, arguments))
            case "user":
                for call, text in _tool_answers(entry):
                    if call in calls:
                        report(ToolAnswer(calls[call], text))
            case "rate_limit_event":
                info = entry.get("rate_limit_info", {})
                if info.get("status") == "rejected" and (at := info.get("resetsAt")):
                    until = datetime.fromtimestamp(at, UTC)
            case "result":
                if entry.get("is_error") or entry.get("subtype") != "success":
                    raise _fault(str(entry.get("result") or entry.get("errors") or ""), until)
                return entry
        report(StillWorking())
    raise _fault(said, until)


def _tools_used(entry: Json) -> Iterator[tuple[str, str, dict[str, Any]]]:
    """The id of each call, its tool and its arguments."""
    for block in entry.get("message", {}).get("content", []):
        if block.get("type") == "tool_use" and block.get("name") != _ANSWER:
            name = str(block.get("name", "")).rpartition("__")[2]
            yield str(block.get("id")), name, block.get("input") or {}


def _tool_answers(entry: Json) -> Iterator[tuple[str, str]]:
    """The id of each call that worked, and the text of its answer."""
    content = entry.get("message", {}).get("content", [])
    for block in content if isinstance(content, list) else []:
        if block.get("type") == "tool_result" and not block.get("is_error"):
            given = block.get("content") or ""
            texts = [given] if isinstance(given, str) else [one.get("text", "") for one in given]
            yield str(block.get("tool_use_id")), "".join(texts)


def _signed_out() -> HarnessError:
    return HarnessError(
        Fault.SIGNED_OUT, "Nobody is signed in to Claude Code. Start `claude` in a terminal, and sign in."
    )


def _fault(text: str, until: datetime | None) -> HarnessError:
    """The program's own words stay out, because they can hold the name of the account."""
    if until or _LIMIT.search(text):
        return HarnessError(Fault.LIMIT_REACHED, "The limit of the subscription is reached.", until)
    if _SIGNED_OUT.search(text):
        return _signed_out()
    return HarnessError(Fault.FAILED, "Claude Code stopped with a fault.")
