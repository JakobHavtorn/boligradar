"""Runs collections one at a time: directly for the command line, or in the background for the page."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime, timedelta
from typing import NamedTuple

from boligradar.app.collect import Outcome, Progress, collect
from boligradar.app.combine import combine_homes
from boligradar.app.database import AlreadyCollecting, Database
from boligradar.app.home_store import now
from boligradar.app.look_up import Registers, look_up_all
from boligradar.app.read_pages import PageReading
from boligradar.app.run_store import RunStore
from boligradar.app.source_list import Sources
from boligradar.model import Area
from boligradar.sources.base import AreaNotCovered, PageReader, SourceError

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
    stopped: dict[str, SourceError],
    clock: Callable[[], datetime] = now,
) -> Iterator[Finished]:
    """Collect each area from each index, one after the other.

    `stopped` has the sources that failed, with the reason. They get no requests, and the round adds to it.
    Raises `AlreadyCollecting` when another round runs, also in another process.
    """
    with database.collecting():
        RunStore(database).close_interrupted(clock())
        RunStore(database).switch_on(sources.indexes.keys(), clock())
        indexes = {name: create() for name, create in sources.indexes.items()}
        readers: dict[str, PageReader] = {
            name: index for name, index in indexes.items() if isinstance(index, PageReader)
        }
        readers |= {name: create() for name, create in sources.readers.items()}
        pages = PageReading(readers, stopped)
        for area in areas:
            for name, index in indexes.items():
                if name in stopped:
                    continue

                def tell(progress: Progress, name: str = name, area: Area = area) -> None:
                    report(Activity(name, area, progress))

                result: Outcome | SourceError
                try:
                    result = collect(index, area, database, pages, tell, clock, sources.indexes.keys())
                except SourceError as error:
                    if not isinstance(error, AreaNotCovered):
                        stopped[name] = error
                    result = error
                combine_homes(database, clock)
                yield Finished(name, area, result)


class Collector:
    """Collects in the background. The page asks for areas, and reads how far the work is."""

    def __init__(
        self,
        database: Database,
        sources: Sources,
        clock: Callable[[], datetime] = now,
        registers: Registers | None = None,
    ) -> None:
        """Without `registers`, no address and no border is looked up."""
        self._database = database
        self._sources = sources
        self._registers = registers
        self._clock = clock
        self._runs = RunStore(database)
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._waiting: dict[Area, None] = {}
        # The sources that failed, with the reason. They get no requests until the user asks.
        self._stopped: dict[str, SourceError] = {}
        self.activity: Activity | None = None
        self.problem: str | None = None
        """Why the last round could not start or go on, apart from the errors of a source."""
        self.register_problem: str | None = None
        """Why some addresses or borders have not been looked up."""

    @property
    def source_names(self) -> list[str]:
        """The indexes, because only they find homes."""
        return list(self._sources.indexes)

    @property
    def waiting(self) -> int:
        return len(self._waiting)

    @property
    def is_running(self) -> bool:
        return self._thread is not None

    def collect_all(self, areas: Iterable[Area]) -> None:
        """Collect all these areas, because the user asked for it. Sources that failed get a new chance."""
        self._stopped.clear()
        self._add(areas)

    def collect_due(self, areas: Iterable[Area]) -> None:
        """Collect the areas whose last complete run is too old, or that have none.

        Homes and borders that wait for a register are looked up, also when no area is due.
        """
        results, limit = self._runs.results(), self._clock() - MAX_AGE

        def is_due(source: str, area: Area) -> bool:
            result = results.get((source, area))
            return result is None or result.last_complete is None or result.last_complete < limit

        due = [area for area in areas if any(is_due(name, area) for name in self._sources.indexes)]
        self._add(due, start=self._registers is not None)

    def collect_new(self, areas: Iterable[Area]) -> None:
        """Collect the areas that nobody has tried yet.

        The page calls this after every change of a search. So an area that failed waits for the user, and so
        do all areas of a source that failed.
        """
        self._add(self.untried(areas))

    def look_up(self) -> None:
        """Look up the homes and borders that wait for a register."""
        self._add([], start=self._registers is not None)

    def untried(self, areas: Iterable[Area]) -> list[Area]:
        """The areas that `collect_new` would collect."""
        results = self._runs.results()
        usable = [name for name in self._sources.indexes if name not in self._stopped]
        return [area for area in areas if any((name, area) not in results for name in usable)]

    def wait(self, seconds: float) -> None:
        """Wait until all work is done. For tests."""
        if thread := self._thread:
            thread.join(seconds)

    def _add(self, areas: Iterable[Area], *, start: bool = False) -> None:
        """`start` also starts the work when no area waits."""
        with self._lock:
            now_reading = self.activity.area if self.activity else None
            self._waiting.update((area, None) for area in sorted(areas, key=str) if area != now_reading)
            has_work = start or (self._waiting and self._sources.indexes)
            if has_work and self._thread is None:
                self._thread = threading.Thread(target=self._work, name="collector", daemon=True)
                self._thread.start()

    def _work(self) -> None:
        while True:
            problem = None
            self._look_up()  # Before the round, so that a new region has its border on the map at once.
            if self._waiting:
                problem = self._run_round()
                self._look_up()
            with self._lock:
                self.activity, self.problem = None, problem
                if problem:
                    self._waiting.clear()
                if not self._waiting:
                    self._thread = None
                    return

    def _run_round(self) -> str | None:
        try:
            for _ in collect_round(
                self._sources, self._areas(), self._database, self._report, self._stopped, self._clock
            ):
                pass
        except AlreadyCollecting as error:
            return str(error)
        except Exception as error:
            # The thread must end in a known state, or the page would show a collection that never ends.
            logging.getLogger(__name__).exception("collecting stopped")
            return f"Collecting stopped because of a fault: {error}"
        return None

    def _look_up(self) -> None:
        if self._registers is None:
            return
        try:
            self.register_problem = look_up_all(self._registers, self._database, self._clock)
            combine_homes(self._database, self._clock)
        except Exception as error:
            logging.getLogger(__name__).exception("looking up in the registers stopped")
            self.register_problem = f"Looking up addresses stopped because of a fault: {type(error).__name__}"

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
