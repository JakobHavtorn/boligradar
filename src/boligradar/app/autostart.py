"""Starts Boligradar by itself when the user signs in: a LaunchAgent on macOS, a systemd service on Linux.

Both belong to the user, so no rights of an administrator are needed. It is off until the user switches it on.
"""

from __future__ import annotations

import json
import os
import plistlib
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from pathlib import Path

LABEL = "local.boligradar"
UNIT = "boligradar.service"
# A program that the system starts gets a short PATH. These are the usual places of uv and the models.
_USUAL_PLACES = (
    "~/.local/bin",
    "~/.npm-global/bin",
    "~/.opencode/bin",
    "/opt/homebrew/bin",
    "/usr/local/bin",
)
_PROGRAMS = ("claude", "opencode", "uv")
_MOST_STARTS = 5
_WITHIN = timedelta(minutes=10)

type Run = Callable[[Sequence[str]], int]  # runs a command, and gives its exit code


class AutostartError(Exception):
    """The system did not accept the change."""


class State(StrEnum):
    OFF = "off"
    ON = "on"
    ON_NOT_LOADED = "on, but the system has not loaded it"


@dataclass(frozen=True)
class Start:
    """What the system starts, and the PATH that it gets."""

    arguments: tuple[str, ...]
    path: str

    @property
    def missing(self) -> list[str]:
        """The programs of the model and uv that the PATH does not find."""
        return [name for name in _PROGRAMS if shutil.which(name, path=self.path) is None]


def start_for(folder: Path, port: int, path_now: str, home: Path) -> Start:
    """`serve` with the data folder of now, and the PATH of now with the usual places of the programs."""
    places = [
        *path_now.split(os.pathsep),
        *(str(Path(one.replace("~", str(home), 1))) for one in _USUAL_PLACES),
    ]
    arguments = (sys.executable, "-m", "boligradar.app.cli", "--data", str(folder.resolve()))
    return Start(
        (*arguments, "serve", "--port", str(port), "--autostarted"),
        os.pathsep.join(dict.fromkeys(one for one in places if one)),
    )


def _run(command: Sequence[str]) -> int:
    return subprocess.run(command, capture_output=True, check=False).returncode


class Autostart:
    def __init__(
        self, home: Path, system: str = sys.platform, run: Run = _run, uid: Callable[[], int] = os.getuid
    ) -> None:
        if system not in ("darwin", "linux"):
            raise AutostartError("Boligradar can start by itself on macOS and Linux only.")
        self._home, self._is_mac, self._run, self._uid = home, system == "darwin", run, uid

    @property
    def file(self) -> Path:
        """What `on` makes."""
        if self._is_mac:
            return self._home / "Library" / "LaunchAgents" / f"{LABEL}.plist"
        return self._home / ".config" / "systemd" / "user" / UNIT

    def on(self, start: Start) -> None:
        """Raises AutostartError when the system does not load it. It then leaves nothing behind."""
        self.file.parent.mkdir(parents=True, exist_ok=True)
        if self._is_mac:
            self._run(["launchctl", "bootout", self._service])  # an older one, if there is one
            self.file.write_bytes(plistlib.dumps(_launch_agent(start)))
            commands = [["launchctl", "bootstrap", f"gui/{self._uid()}", str(self.file)]]
        else:
            self.file.write_text(_unit(start))
            commands = [
                ["systemctl", "--user", "daemon-reload"],
                ["systemctl", "--user", "enable", "--now", UNIT],
            ]
        for command in commands:
            if self._run(command) != 0:
                self.off()
                raise AutostartError(f"The system did not accept it: {' '.join(command[:3])} failed.")

    def off(self) -> bool:
        """Removes all that `on` made. Gives whether there was something."""
        was_on = self.file.exists()
        if self._is_mac:
            self._run(["launchctl", "bootout", self._service])
            self.file.unlink(missing_ok=True)
        else:
            self._run(["systemctl", "--user", "disable", "--now", UNIT])
            self.file.unlink(missing_ok=True)
            self._run(["systemctl", "--user", "daemon-reload"])
        return was_on

    def state(self) -> State:
        if not self.file.exists():
            return State.OFF
        command = (
            ["launchctl", "print", self._service]
            if self._is_mac
            else ["systemctl", "--user", "is-enabled", UNIT]
        )
        return State.ON if self._run(command) == 0 else State.ON_NOT_LOADED

    @property
    def _service(self) -> str:
        return f"gui/{self._uid()}/{LABEL}"


def _launch_agent(start: Start) -> dict[str, object]:
    return {
        "Label": LABEL,
        "ProgramArguments": list(start.arguments),
        "EnvironmentVariables": {"PATH": start.path},
        "RunAtLoad": True,
        "KeepAlive": {"SuccessfulExit": False},  # again after a crash only. `StartGuard` stops a loop.
        "ThrottleInterval": 30,
        # The program writes its own log, whose size has a limit.
        "StandardOutPath": "/dev/null",
        "StandardErrorPath": "/dev/null",
    }


def _unit(start: Start) -> str:
    return "\n".join(
        [
            "[Unit]",
            "Description=Boligradar",
            f"StartLimitIntervalSec={int(_WITHIN.total_seconds())}",
            f"StartLimitBurst={_MOST_STARTS}",
            "",
            "[Service]",
            f"ExecStart={' '.join(map(_quoted, start.arguments))}",
            f"Environment={_quoted(f'PATH={start.path}')}",
            "Restart=on-failure",
            "RestartSec=10",
            "StandardOutput=null",
            "StandardError=null",
            "",
            "[Install]",
            "WantedBy=default.target",
            "",
        ]
    )


def _quoted(text: str) -> str:
    """As systemd reads one word. A percent sign starts a specifier there."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%") + '"'


class StartGuard:
    """Counts the starts by the system, so that a program that crashes at once does not start in a loop."""

    def __init__(self, file: Path) -> None:
        self._file = file

    def allows(self, at: datetime) -> bool:
        """Records this start. False after too many starts in a short time."""
        recent = [one for one in self._starts() if at - one < _WITHIN] + [at]
        self._file.parent.mkdir(parents=True, exist_ok=True)
        self._file.write_text(json.dumps([one.isoformat() for one in recent]))
        return len(recent) <= _MOST_STARTS

    def _starts(self) -> list[datetime]:
        try:
            return [datetime.fromisoformat(one) for one in json.loads(self._file.read_text())]
        except (OSError, ValueError, TypeError):
            return []
