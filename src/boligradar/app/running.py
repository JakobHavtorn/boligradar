"""What `serve` checks before it starts, and where it logs when the system started it."""

from __future__ import annotations

import http.client
import json
import logging
import socket
import sys
import threading
import traceback
import urllib.request
from enum import StrEnum
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType
from typing import Any

NAME = "Boligradar"  # what `/api/about` says, so that a second start knows the first one
LOG_FILE = Path("logs") / "boligradar.log"
STARTS_FILE = Path("logs") / "starts.json"
_LOG_SIZE = 1_000_000  # bytes, of each of the two files


class Owner(StrEnum):
    NOBODY = "nobody"
    BOLIGRADAR = "boligradar"
    OTHER = "other"


def owner_of(port: int) -> Owner:
    """Who listens on the port on this computer."""
    try:
        socket.create_connection(("127.0.0.1", port), timeout=1).close()
    except OSError:
        return Owner.NOBODY
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/about", timeout=3) as answer:
            said = json.loads(answer.read())
    except (OSError, ValueError, http.client.HTTPException):  # The last one: it does not speak HTTP.
        return Owner.OTHER
    return Owner.BOLIGRADAR if isinstance(said, dict) and said.get("name") == NAME else Owner.OTHER


class _WithoutValues(logging.Formatter):
    """Writes the code and the type of a fault, but not its message, which can hold an address or a link."""

    def formatException(self, ei: Any) -> str:
        _, error, trace = ei
        faults: list[str] = []
        while error is not None:
            faults.append("".join(traceback.format_tb(trace)) + type(error).__name__)
            error = error.__cause__ or (None if error.__suppress_context__ else error.__context__)
            trace = error.__traceback__ if error else None
        return "\ncaused by\n".join(faults)


def log_to(file: Path) -> None:
    """Warnings, faults and crashes go to the file, also those of a thread.

    It has two parts of a limited size.

    The messages of the program name no key, budget or address. A traceback names code, not values.
    """
    file.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(file, maxBytes=_LOG_SIZE, backupCount=1, encoding="utf-8")
    handler.setFormatter(_WithoutValues("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.WARNING, handlers=[handler], force=True)

    def crashed(kind: type[BaseException], error: BaseException, trace: TracebackType | None) -> None:
        logging.getLogger("boligradar").critical("Boligradar stopped", exc_info=(kind, error, trace))

    def thread_crashed(crash: threading.ExceptHookArgs) -> None:
        name = crash.thread.name if crash.thread else "a thread"
        fault = (crash.exc_type, crash.exc_value or crash.exc_type(), crash.exc_traceback)
        logging.getLogger("boligradar").error("The thread %s stopped", name, exc_info=fault)

    sys.excepthook = crashed
    threading.excepthook = thread_crashed
