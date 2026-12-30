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
from boligradar.app.run_store import RunStore, Wanted
from boligradar.app.site_store import Checking, look_up_sites
from boligradar.app.source_list import Sources
from boligradar.model import Area, HomeType
from boligradar.sources.base import AreaNotCovered, PageReader, SourceError

FRESH_FOR = timedelta(hours=6)  # an area whose last run is older than this is collected again by itself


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
    wanted: Iterable[tuple[Area, frozenset[HomeType]]],
    database: Database,
    report: Callable[[Activity], None],
    stopped: dict[str, SourceError],
    clock: Callable[[], datetime] = now,
) -> Iterator[Finished]:
    """Collect the wanted home types in each area from each index, one after the other.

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
        for area, home_types in wanted:
            for name, index in indexes.items():
                if name in stopped:
                    continue

                def tell(progress: Progress, name: str = name, area: Area = area) -> None:
                    report(Activity(name, area, progress))

                result: Outcome | SourceError
                try:
                    result = collect(
                        index, area, home_types, database, pages, tell, clock, sources.indexes.keys()
                    )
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
        self._waiting: dict[Area, frozenset[HomeType]] = {}
        self._reading: tuple[Area, frozenset[HomeType]] | None = None
        # The sources that failed, with the reason. They get no requests until the user asks.
        self._stopped: dict[str, SourceError] = {}
        self.on_done: Callable[[], None] = lambda: None
        """Called after each time that the collector has worked."""
        self.activity: Activity | None = None
        self.checking: Checking | None = None
        """How far the questions about the places of the homes are, while they run."""
        self.problem: str | None = None
        """Why the last round could not start or go on, apart from the errors of a source."""
        self.register_problem: str | None = None
        """Why some addresses, borders or places have not been looked up."""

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

    def collect_all(self, wanted: Wanted) -> None:
        """Collect all these areas, because the user asked for it. Sources that failed get a new chance."""
        self._stopped.clear()
        self._add(wanted)

    def collect_due(self, wanted: Wanted) -> None:
        """Collect the areas that an index has not read for FRESH_FOR, or not with all these home types.

        It reads only the local database, so it is cheap to call often: at the start, when the page opens or
        comes back, and every CHECK_EVERY. An area that runs or waits now is not added twice. A source that
        failed in this process gets no requests: it waits for the user. A run that ended without being
        complete counts as a run, so it is tried again after FRESH_FOR, and not at the next check. An index
        that does not cover an area never makes the area due. Homes and borders that wait for a register are
        looked up, also when no area is due.
        """
        results, limit = self._runs.results(), self._clock() - FRESH_FOR

        def is_due(source: str, area: Area) -> bool:
            result = results.get((source, area))
            if result is None or not wanted[area] <= result.home_types:
                return True
            return result.covered and result.finished < limit

        usable = [name for name in self._sources.indexes if name not in self._stopped]
        due = [area for area in wanted if any(is_due(name, area) for name in usable)]
        self._add({area: wanted[area] for area in due}, start=self._registers is not None)

    def collect_new(self, wanted: Wanted) -> None:
        """Collect the areas that nobody has tried yet, or not with all these home types.

        The page calls this after every change of a search. So an area that failed waits for the user, and so
        do all areas of a source that failed.
        """
        self._add({area: wanted[area] for area in self.untried(wanted)})

    def look_up(self) -> None:
        """Look up the homes and borders that wait for a register."""
        self._add({}, start=self._registers is not None)

    def untried(self, wanted: Wanted) -> list[Area]:
        """The areas that `collect_new` would collect."""
        results = self._runs.results()
        usable = [name for name in self._sources.indexes if name not in self._stopped]

        def is_tried(source: str, area: Area) -> bool:
            result = results.get((source, area))
            return result is not None and wanted[area] <= result.home_types

        return [area for area in wanted if not all(is_tried(name, area) for name in usable)]

    def wait(self, seconds: float) -> None:
        """Wait until all work is done. For tests."""
        if thread := self._thread:
            thread.join(seconds)

    def _add(self, wanted: Wanted, *, start: bool = False) -> None:
        """`start` also starts the work when no area waits."""
        with self._lock:
            for area in sorted(wanted, key=str):
                is_read_now = self._reading and self._reading[0] == area and wanted[area] <= self._reading[1]
                if not is_read_now:
                    self._waiting[area] = wanted[area] | self._waiting.get(area, frozenset())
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
            self.activity = None
            self._look_up_sites()
            with self._lock:
                self.checking, self.problem, self._reading = None, problem, None
                if problem:
                    self._waiting.clear()
                if not self._waiting:
                    self._thread = None
                    break
        self.on_done()

    def _run_round(self) -> str | None:
        try:
            for _ in collect_round(
                self._sources, self._next_areas(), self._database, self._report, self._stopped, self._clock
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

    def _look_up_sites(self) -> None:
        """Ask about the places of the homes. An area that arrives in the meantime comes first."""
        if self._registers is None:
            return

        def report(checking: Checking) -> None:
            self.checking = checking

        try:
            problem = look_up_sites(
                self._registers.sites, self._database, self._clock, report, lambda: bool(self._waiting)
            )
            self.register_problem = self.register_problem or problem
        except Exception as error:
            logging.getLogger(__name__).exception("asking about the places of the homes stopped")
            self.register_problem = f"Checking the places stopped because of a fault: {type(error).__name__}"

    def _next_areas(self) -> Iterator[tuple[Area, frozenset[HomeType]]]:
        """The waiting areas, also those that arrive during the round."""
        while True:
            with self._lock:
                self._reading = next(iter(self._waiting.items()), None)
                if self._reading is None:
                    return
                del self._waiting[self._reading[0]]
                reading = self._reading
            yield reading

    def _report(self, activity: Activity) -> None:
        self.activity = activity
