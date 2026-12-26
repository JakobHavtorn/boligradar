"""Runs collections one at a time: directly for the command line, or in the background for the page."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime, timedelta
from typing import NamedTuple

from boligradar.app.collect import Outcome, Progress, collect
from boligradar.app.database import AlreadyCollecting, Database
from boligradar.app.home_store import now
from boligradar.app.run_store import RunStore
from boligradar.app.source_list import Sources
from boligradar.model import Area
from boligradar.sources.base import SourceError

MAX_AGE = timedelta(days=1)


class Finished(NamedTuple):
    source: str
    area: Area
    result: Outcome | SourceError


class Activity(NamedTuple):
    """What a collection does at this moment."""

    source: str
    area: Area
    progress: Progress


def collect_round(
    sources: Sources,
    areas: Iterable[Area],
    database: Database,
    report: Callable[[Activity], None],
    clock: Callable[[], datetime] = now,
) -> Iterator[Finished]:
    """Collect each area from each source, one after the other.

    A source that fails gets no more requests in this round. Raises `AlreadyCollecting` when another round
    runs, also in another process.
    """
    with database.collecting():
        RunStore(database).close_interrupted(clock())
        working = {name: create() for name, create in sources.items()}
        for area in areas:
            for name, source in list(working.items()):

                def tell(progress: Progress, name: str = name, area: Area = area) -> None:
                    report(Activity(name, area, progress))

                try:
                    yield Finished(name, area, collect(source, area, database, tell, clock))
                except SourceError as error:
                    del working[name]
                    yield Finished(name, area, error)


class Collector:
    """Collects in the background. The page asks for areas, and reads how far the work is."""

    def __init__(self, database: Database, sources: Sources, clock: Callable[[], datetime] = now) -> None:
        self._database = database
        self._sources = sources
        self._clock = clock
        self._runs = RunStore(database)
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._waiting: dict[Area, None] = {}
        self._failed: set[str] = set()
        self.activity: Activity | None = None
        self.problem: str | None = None
        """Why the last round could not start or go on, apart from the errors of a source."""

    @property
    def source_names(self) -> list[str]:
        return list(self._sources)

    @property
    def waiting(self) -> int:
        return len(self._waiting)

    @property
    def is_running(self) -> bool:
        return self._thread is not None

    def collect_all(self, areas: Iterable[Area]) -> None:
        """Collect all these areas, because the user asked for it. Sources that failed get a new chance."""
        with self._lock:
            self._failed.clear()
        self._add(areas)

    def collect_due(self, areas: Iterable[Area]) -> None:
        """Collect the areas whose last complete run is too old, or that have none."""
        results, limit = self._runs.results(), self._clock() - MAX_AGE

        def is_due(source: str, area: Area) -> bool:
            result = results.get((source, area))
            return result is None or result.last_complete is None or result.last_complete < limit

        self._add(area for area in areas if any(is_due(name, area) for name in self._sources))

    def collect_new(self, areas: Iterable[Area]) -> None:
        """Collect the areas that nobody has tried yet.

        The page calls this after every change of a search. So an area that failed waits for the user, and so
        do all areas of a source that failed.
        """
        results = self._runs.results()
        with self._lock:
            usable = [name for name in self._sources if name not in self._failed]
        self._add(area for area in areas if any((name, area) not in results for name in usable))

    def wait(self, seconds: float) -> None:
        """Wait until all work is done. For tests."""
        if thread := self._thread:
            thread.join(seconds)

    def _add(self, areas: Iterable[Area]) -> None:
        with self._lock:
            now_reading = self.activity.area if self.activity else None
            self._waiting.update((area, None) for area in sorted(areas, key=str) if area != now_reading)
            if self._waiting and self._sources and self._thread is None:
                self._thread = threading.Thread(target=self._work, name="collector", daemon=True)
                self._thread.start()

    def _work(self) -> None:
        while True:
            problem = self._run_round()
            with self._lock:
                self.activity, self.problem = None, problem
                if problem:
                    self._waiting.clear()
                if not self._waiting:
                    self._thread = None
                    return

    def _run_round(self) -> str | None:
        try:
            for done in collect_round(
                self._sources, self._areas(), self._database, self._report, self._clock
            ):
                if isinstance(done.result, SourceError):
                    with self._lock:
                        self._failed.add(done.source)
        except AlreadyCollecting as error:
            return str(error)
        except Exception as error:
            # The thread must end in a known state, or the page would show a collection that never ends.
            logging.getLogger(__name__).exception("collecting stopped")
            return f"Collecting stopped because of a fault: {error}"
        return None

    def _areas(self) -> Iterator[Area]:
        """The waiting areas, also those that arrive during the round."""
        while True:
            with self._lock:
                area = next(iter(self._waiting), None)
                if area is None:
                    return
                del self._waiting[area]
            yield area

    def _report(self, activity: Activity) -> None:
        self.activity = activity
