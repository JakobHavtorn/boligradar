"""Work in the background. Only this module starts and ends the threads of `app`.

A thread that ends without a word leaves a page that waits forever. So here every fault goes to the log and to
`on_fault`, and after it the work can start again.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import datetime
from typing import NamedTuple

from boligradar.model import Sentence, TextKey, sentence

AFTER_COLLECTING = sentence(TextKey.REASON_AFTER_COLLECTING)


class Queue(NamedTuple):
    """What a worker says about the things that it still has to do."""

    waiting: int = 0  # without what the worker does now
    reason: Sentence | None = None  # why it does not continue
    until: datetime | None = None


class Worker:
    """Repeats a step in a thread of its own, until the step has nothing more to do.

    `step` does one thing, and returns whether to continue. A wake during a step gives one more step, so
    nothing that arrives late is forgotten. After a fault, the worker rests until the next wake.
    """

    def __init__(
        self,
        name: str,
        step: Callable[[], bool],
        *,
        on_fault: Callable[[Exception], None] = lambda _: None,
        on_rest: Callable[[], None] = lambda: None,
        every: float | None = None,
    ) -> None:
        """`on_rest` is called each time that the work is done, when `is_working` is false again.

        With `every`, the worker also wakes by itself, so many seconds after it came to rest.
        """
        self._name = name
        self._step = step
        self._on_fault = on_fault
        self._on_rest = on_rest
        self._every = every
        self._lock = threading.Lock()
        self._bell = threading.Event()  # ends the rest of a worker with `every`
        self._thread: threading.Thread | None = None
        self._has_thread = False  # whether a thread will still see a wake
        self._is_working = False
        self._is_woken = False
        self._is_closed = False

    @property
    def is_working(self) -> bool:
        return self._is_working

    def wake(self) -> None:
        """There can be something to do. Nothing happens after `close`."""
        with self._lock:
            if self._is_closed:
                return
            self._is_woken = self._is_working = True
            self._bell.set()
            if not self._has_thread:
                self._has_thread = True
                self._thread = threading.Thread(target=self._run, name=self._name, daemon=True)
                self._thread.start()

    def close(self) -> None:
        """Begin no other step. The present one continues."""
        with self._lock:
            self._is_closed = True
            self._bell.set()

    def wait(self, seconds: float) -> None:
        """Wait until the thread ends. With `every`, that is only after `close`."""
        if thread := self._thread:
            thread.join(seconds)

    def _run(self) -> None:
        while True:
            with self._lock:
                self._is_woken = False
                self._bell.clear()
            goes_on = self._try_step()
            with self._lock:
                if (goes_on or self._is_woken) and not self._is_closed:
                    continue
                self._is_working = False
                ends = self._every is None or self._is_closed
                self._has_thread = not ends
            _guard(self._name, self._on_rest)
            if ends:
                return
            self._bell.wait(self._every)
            with self._lock:
                if self._is_closed:
                    self._has_thread = False
                    return
                self._is_working = True

    def _try_step(self) -> bool:
        try:
            return self._step()
        except Exception as error:
            _report(self._name, error, self._on_fault)
            return False


class Task[Key]:
    """One piece of work that somebody can stop. Its key is free again when it ends, however it ends."""

    def __init__(self, name: str, key: Key, tasks: Tasks[Key]) -> None:
        self._name = name
        self._tasks = tasks
        self._stop = threading.Event()
        self.key = key

    @property
    def is_stopped(self) -> bool:
        """The work must look at this now and then."""
        return self._stop.is_set()

    def stop(self) -> None:
        self._stop.set()

    def run(self, work: Callable[[], None], on_fault: Callable[[Exception], None]) -> None:
        """Do the work in this thread."""
        try:
            work()
        except Exception as error:
            _report(self._name, error, on_fault)
        finally:
            self._tasks._end(self)

    def start(self, work: Callable[[], None], on_fault: Callable[[Exception], None]) -> None:
        """Do the work in a thread of its own."""
        thread = threading.Thread(target=self.run, args=(work, on_fault), name=self._name, daemon=True)
        self._tasks._keep(thread)
        thread.start()


class Tasks[Key]:
    """Pieces of work that run at the same time, at most one for each key."""

    def __init__(self, name: str) -> None:
        self._name = name
        self._lock = threading.Lock()
        self._running: dict[Key, Task[Key]] = {}
        self._threads: list[threading.Thread] = []

    def claim(self, key: Key) -> Task[Key] | None:
        """The right to work on this key. The caller must then run or start the task. None while one runs."""
        with self._lock:
            if key in self._running:
                return None
            task = self._running[key] = Task(self._name, key, self)
            return task

    def stop(self, key: Key) -> None:
        with self._lock:
            task = self._running.get(key)
        if task:
            task.stop()

    def running(self) -> list[Key]:
        with self._lock:
            return list(self._running)

    def wait(self, seconds: float) -> None:
        """Until all is done. For tests."""
        for thread in self._threads:
            thread.join(seconds)

    def _keep(self, thread: threading.Thread) -> None:
        with self._lock:
            self._threads = [*(one for one in self._threads if one.is_alive()), thread]

    def _end(self, task: Task[Key]) -> None:
        with self._lock:
            del self._running[task.key]


def in_words(what: TextKey, error: Exception) -> Sentence:
    """A fault for the user, as a sentence. The message of the error can hold private data, so only its
    type is in it."""
    return sentence(what, type(error).__name__)


def _report(name: str, error: Exception, on_fault: Callable[[Exception], None]) -> None:
    logging.getLogger(__name__).error("the work on %s stopped", name, exc_info=error)
    _guard(name, lambda: on_fault(error))


def _guard(name: str, call: Callable[[], None]) -> None:
    try:
        call()
    except Exception:
        logging.getLogger(__name__).exception("a fault after the work on %s", name)
