"""A download that runs in the background, and that the user can follow and stop."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import NamedTuple


class Progress(NamedTuple):
    done: int  # bytes
    total: int  # 0 until it is known


class _Stopped(Exception):
    """The user stopped the download."""


class Download:
    def __init__(
        self, name: str, work: Callable[[Callable[[int, int], None]], None], failure: type[Exception]
    ) -> None:
        """`work` gets a function to report its progress. A `failure` that it raises is for the user."""
        self._name = name
        self._work = work
        self._failure = failure
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self.progress: Progress | None = None  # None when no download runs
        self.problem: str | None = None  # why the last download failed

    def start(self) -> None:
        """Start, unless it already runs."""
        with self._lock:
            if self._thread is None:
                self._stop.clear()
                self.progress, self.problem = Progress(0, 0), None
                self._thread = threading.Thread(target=self._run, name=self._name, daemon=True)
                self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def wait(self, seconds: float) -> None:
        """Wait until the download ends. For tests."""
        if thread := self._thread:
            thread.join(seconds)

    def _run(self) -> None:
        problem = None
        try:
            self._work(self._report)
        except _Stopped:
            pass
        except self._failure as error:
            problem = str(error)
        except Exception as error:
            # The thread must end in a known state, or the page would show a download that never ends.
            logging.getLogger(__name__).exception("the download of the %s stopped", self._name)
            problem = f"The download stopped because of a fault: {type(error).__name__}"
        with self._lock:
            self.progress, self.problem, self._thread = None, problem, None

    def _report(self, done: int, total: int) -> None:
        if self._stop.is_set():
            raise _Stopped
        self.progress = Progress(done, total)
