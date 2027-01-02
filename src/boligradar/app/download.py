"""A download that runs in the background, and that the user can follow and stop."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import NamedTuple

from boligradar.app.work import Worker, in_words
from boligradar.model import Sentence, TextKey, unkeyed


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
        self._work = work
        self._failure = failure
        self._lock = threading.Lock()
        self._worker = Worker(name, self._run, on_fault=self._fail)
        self._stop = threading.Event()
        self.progress: Progress | None = None  # None when no download runs
        self.problem: Sentence | None = None  # why the last download failed

    def start(self) -> None:
        """Start, unless it already runs."""
        with self._lock:
            if self.progress is not None:
                return
            self._stop.clear()
            self.progress, self.problem = Progress(0, 0), None
        self._worker.wake()

    def stop(self) -> None:
        self._stop.set()

    def wait(self, seconds: float) -> None:
        """Wait until the download ends. For tests."""
        self._worker.wait(seconds)

    def _run(self) -> bool:
        if self.progress is None:
            return False
        problem = None
        try:
            self._work(self._report)
        except _Stopped:
            pass
        except self._failure as error:
            problem = unkeyed(str(error))
        self._end(problem)
        return False

    def _fail(self, error: Exception) -> None:
        self._end(in_words(TextKey.ERROR_DOWNLOAD_FAULT, error))

    def _end(self, problem: Sentence | None) -> None:
        with self._lock:
            self.progress, self.problem = None, problem

    def _report(self, done: int, total: int) -> None:
        if self._stop.is_set():
            raise _Stopped
        self.progress = Progress(done, total)
