"""What `serve` checks before it starts, and where it logs when the system started it."""

from __future__ import annotations

import json
import logging
import socket
import sys
import urllib.request
from enum import StrEnum
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType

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
    except (OSError, ValueError):
        return Owner.OTHER
    return Owner.BOLIGRADAR if isinstance(said, dict) and said.get("name") == NAME else Owner.OTHER


def log_to(file: Path) -> None:
    """Warnings, faults and crashes go to the file. It has two parts of a limited size.

    The messages of the program name no key, budget or address. A traceback names code, not values.
    """
    file.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(file, maxBytes=_LOG_SIZE, backupCount=1, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.WARNING, handlers=[handler], force=True)

    def crashed(kind: type[BaseException], error: BaseException, trace: TracebackType | None) -> None:
        logging.getLogger("boligradar").critical("Boligradar stopped", exc_info=(kind, error, trace))

    sys.excepthook = crashed
