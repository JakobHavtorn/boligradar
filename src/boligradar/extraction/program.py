"""Runs the program of a harness."""

from __future__ import annotations

import contextlib
import json
import os
import queue
import subprocess
import threading
import time
from collections.abc import Generator, Mapping, Sequence
from pathlib import Path

from boligradar.extraction.harness import Fault, HarnessError, Json

# What a program needs to run and to find its own sign-in. All else stays out: a key or an address in the
# shell that starts Boligradar must never decide which account gets the data.
_PASSED_ON = (
    "PATH",
    "HOME",
    "USER",
    "LOGNAME",
    "SHELL",
    "TMPDIR",
    "LANG",
    "LC_ALL",
    "SYSTEMROOT",
    "USERPROFILE",
    "APPDATA",
    "LOCALAPPDATA",
    "HTTPS_PROXY",
    "NO_PROXY",
    "NODE_EXTRA_CA_CERTS",
)
_LOOK_EVERY = 0.2  # seconds


def environment(**own: str) -> dict[str, str]:
    return {name: os.environ[name] for name in _PASSED_ON if name in os.environ} | own


def lines_of(
    command: Sequence[str], text: str, folder: Path, env: Mapping[str, str], timeout: float
) -> Generator[str | None]:
    """Each line that the program writes, and None while it is silent. The program ends with the iterator.

    Raises HarnessError when the program is missing or takes too long.
    """
    try:
        program = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            cwd=folder,
            env=dict(env),
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as error:
        raise HarnessError(
            Fault.MISSING_PROGRAM, f"The program {command[0]} is not on this computer."
        ) from error
    assert program.stdin is not None
    assert program.stdout is not None
    given, taken = program.stdin, program.stdout
    lines: queue.Queue[str | None] = queue.Queue()

    def write() -> None:
        with contextlib.suppress(OSError), given:  # The program can stop before it has read everything.
            given.write(text)

    def read() -> None:
        with contextlib.suppress(ValueError):  # Someone closed the file.
            for line in taken:
                lines.put(line)
        lines.put(None)

    threads = [threading.Thread(target=one, daemon=True) for one in (write, read)]
    for thread in threads:
        thread.start()
    end = time.monotonic() + timeout
    try:
        while True:
            try:
                line = lines.get(timeout=_LOOK_EVERY)
            except queue.Empty:
                yield None
            else:
                if line is None:
                    return
                yield line
            if time.monotonic() > end:
                raise HarnessError(Fault.TIME_UP, f"The model had no answer after {timeout:.0f} seconds.")
    finally:
        program.kill()
        program.wait()
        for thread in threads:
            thread.join(1)
        taken.close()


def entry_of(line: str | None) -> Json | None:
    """The JSON object in a line, if the line is one."""
    if not line or not line.startswith("{"):
        return None
    try:
        entry = json.loads(line)
    except ValueError:
        return None
    return entry if isinstance(entry, dict) else None
