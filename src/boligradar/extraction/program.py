"""Runs the program of a harness."""

from __future__ import annotations

import atexit
import contextlib
import functools
import json
import os
import queue
import signal
import subprocess
import sys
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
            start_new_session=True,  # So that we can end it together with the programs that it starts.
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
    # A session of its own does not end with Boligradar.
    end_with_us = atexit.register(functools.partial(_end, program))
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
        end_with_us()
        atexit.unregister(end_with_us)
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


def _end(program: subprocess.Popen[str]) -> None:
    """End a program and all that it started. The one that we start can be only a wrapper of the real one."""
    if sys.platform == "win32":
        program.kill()
    else:
        with contextlib.suppress(ProcessLookupError, PermissionError):  # All of them have ended.
            os.killpg(program.pid, signal.SIGKILL)
    program.wait()
