"""What a worker in the background says about the things that it still has to do."""

from __future__ import annotations

from datetime import datetime
from typing import NamedTuple

AFTER_COLLECTING = "It goes on after the collection"


class Queue(NamedTuple):
    waiting: int = 0  # without what the worker does now
    reason: str | None = None  # why it does not go on
    until: datetime | None = None
