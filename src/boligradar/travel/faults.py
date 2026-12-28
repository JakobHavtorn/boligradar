"""Faults of the route planner."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def left_out(part: str) -> Iterator[None]:
    """A fault in `part` leaves out only that part, and goes to the log."""
    try:
        yield
    except Exception:
        logging.getLogger(__name__).exception("cannot calculate %s", part)
