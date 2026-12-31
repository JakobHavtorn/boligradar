"""Checks now and then, while the tool runs, whether an area is due for a collection."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from boligradar.app.storage.home_store import now
from boligradar.app.work import Worker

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
        self._last = clock()
        self._worker = Worker("the check for due areas", self._step, every=look_every)

    def start(self) -> None:
        """Start to look. The first check comes CHECK_EVERY after now, because the start has its own check."""
        self._last = self._clock()
        self._worker.wake()

    def stop(self) -> None:
        self._worker.close()
        self._worker.wait(5)

    def look(self) -> bool:
        """Check when CHECK_EVERY has passed on the clock since the last check. True when it checked."""
        at = self._clock()
        if at - self._last < CHECK_EVERY:
            return False
        self._last = at
        self._check()
        return True

    def _step(self) -> bool:
        self.look()
        return False
