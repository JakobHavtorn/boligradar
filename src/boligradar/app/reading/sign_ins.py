"""Finds the accounts on this computer that can run a model, and the one that the settings name."""

from __future__ import annotations

import contextlib
from pathlib import Path
from typing import NamedTuple, Protocol

from boligradar.app.storage.settings import ModelSettings
from boligradar.extraction.claude_code import ClaudeCode
from boligradar.extraction.harness import Harness, HarnessError
from boligradar.extraction.opencode import OpenCode

_CLAUDE_STATE = ".claude.json"  # in each folder that Claude Code has used by CLAUDE_CONFIG_DIR


class SignIn(NamedTuple):
    """One way to a model. Two of them can use the same program with another account."""

    id: str  # the program, and its folder or provider. It has no name of an account
    harness: Harness
    reading: str  # the model that reads homes. Empty when the user has to choose one
    assistant: str


class SignIns(Protocol):
    def usual(self) -> SignIn:
        """The one of the settings, which counts until the user chooses another."""
        ...

    def of(self, sign_in: str) -> SignIn:
        """The one with this id, which `all` gave before. It can be gone by now, and then it does not work."""
        ...

    def all(self) -> list[SignIn]:
        """Each one on this computer, the usual one first. It asks no program for an account."""
        ...


class LocalSignIns:
    def __init__(self, settings: ModelSettings, home: Path | None = None) -> None:
        self._settings = settings
        self._home = home or Path.home()
        self._known: dict[str, SignIn] = {}  # A harness remembers what it still has to delete.

    def usual(self) -> SignIn:
        settings = self._settings
        if settings.harness == "opencode":
            return self.of(f"opencode:{settings.reading.partition('/')[0]}")
        return self.of(self._claude_id(Path(settings.config_folder).expanduser()))

    def of(self, sign_in: str) -> SignIn:
        if sign_in not in self._known:
            self._known[sign_in] = self._make(sign_in)
        return self._known[sign_in]

    def all(self) -> list[SignIn]:
        folders = sorted(file.parent for file in self._home.glob(f".claude-*/{_CLAUDE_STATE}"))
        ids = [self.usual().id, "claude-code", *map(self._claude_id, folders)]
        with contextlib.suppress(HarnessError):  # Without opencode, there are only the others.
            ids += [f"opencode:{one}" for one in OpenCode("", self._opencode_folder()).providers()]
        return [self.of(one) for one in dict.fromkeys(ids)]

    def _make(self, sign_in: str) -> SignIn:
        settings = self._settings
        program, _, place = sign_in.partition(":")
        if program == "opencode":
            is_usual = settings.harness == program and settings.reading.startswith(f"{place}/")
            models = (settings.reading, settings.assistant) if is_usual else ("", "")
            return SignIn(sign_in, OpenCode(place, self._opencode_folder()), *models)
        named = settings if settings.harness == program else ModelSettings()
        return SignIn(sign_in, ClaudeCode(Path(place) if place else None), named.reading, named.assistant)

    def _claude_id(self, folder: Path) -> str:
        """Claude Code finds the sign-in of its usual folder only when nobody names that folder."""
        is_usual = folder in (Path(), self._home / ".claude")
        return "claude-code" if is_usual else f"claude-code:{folder}"

    def _opencode_folder(self) -> Path | None:
        """Where the user describes own providers."""
        if self._settings.harness == "opencode" and self._settings.config_folder:
            return Path(self._settings.config_folder).expanduser()
        usual = self._home / ".config" / "opencode"
        return usual if any((usual / f"opencode.{end}").exists() for end in ("jsonc", "json")) else None
