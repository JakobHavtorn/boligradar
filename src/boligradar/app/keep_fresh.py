"""Checks now and then, while the tool runs, whether an area is due for a collection."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import datetime, timedelta

from boligradar.app.home_store import now

CHECK_EVERY = timedelta(minutes=15)  # on the clock of the wall
_LOOK_EVERY = 60.0  # seconds that the program is awake between two looks at the clock


class KeepFresh:
    """Calls `check` about every CHECK_EVERY, in a thread of its own.

    It looks at the clock of the wall each minute, and not at the time that the program was awake. So after
    the computer has slept, the first check comes within a minute.
    """

    def __init__(
        self, check: Callable[[], None], clock: Callable[[], datetime] = now, look_every: float = _LOOK_EVERY
    ) -> None:
        self._check = check
        self._clock = clock
        self._look_every = look_every
        self._last = clock()
        self._stopped = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        """Start to look. The first check comes CHECK_EVERY after now, because the start has its own check."""
        self._last = self._clock()
        self._thread = threading.Thread(target=self._run, name="keep-fresh", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stopped.set()
        if self._thread:
            self._thread.join(5)

    def look(self) -> bool:
        """Check when CHECK_EVERY has passed on the clock since the last check. True when it checked."""
        at = self._clock()
        if at - self._last < CHECK_EVERY:
            return False
        self._last = at
        try:
            self._check()
        except Exception:
            logging.getLogger(__name__).exception("the check for due areas failed")
        return True

    def _run(self) -> None:
        while not self._stopped.wait(self._look_every):
            self.look()
