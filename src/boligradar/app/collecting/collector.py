"""Runs collections one at a time: directly for the command line, or in the background for the page."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime, timedelta
from typing import NamedTuple

from boligradar.app.collecting.collect import Outcome, Progress, collect
from boligradar.app.collecting.combine import combine_homes
from boligradar.app.collecting.look_up import Registers, look_up_all
from boligradar.app.collecting.read_pages import PageReading
from boligradar.app.collecting.source_list import Sources
from boligradar.app.storage.database import AlreadyCollecting, Database
from boligradar.app.storage.home_store import now
from boligradar.app.storage.run_store import RunStore, Wanted
from boligradar.app.storage.shop_store import ShopStore
from boligradar.app.storage.site_store import Checking, look_up_sites
from boligradar.app.work import Worker, in_words
from boligradar.model import Area, HomeType, Sentence, TextKey, unkeyed
from boligradar.sources.base import AreaNotCovered, PageReader, SourceError

FRESH_FOR = timedelta(hours=6)  # an area whose last run is older than this is collected again by itself


class Finished(NamedTuple):
    source: str
    area: Area
    result: Outcome | SourceError


class Visit(NamedTuple):
    """An area to collect, with what to ask for there."""

    area: Area
    home_types: frozenset[HomeType]
    indexes: frozenset[str]  # the indexes to ask. Another one can have read the area a short time ago.

    def holds(self, other: Visit) -> bool:
        return self.home_types >= other.home_types and self.indexes >= other.indexes

    def with_(self, other: Visit) -> Visit:
        """Both visits of one area in one."""
        return Visit(self.area, self.home_types | other.home_types, self.indexes | other.indexes)


class Activity(NamedTuple):
    """What a collection does at this moment."""

    source: str
    area: Area
    progress: Progress


def collect_round(
    sources: Sources,
    visits: Iterable[Visit],
    database: Database,
    report: Callable[[Activity], None],
    stopped: dict[str, SourceError],
    clock: Callable[[], datetime] = now,
) -> Iterator[Finished]:
    """Make each visit, one index after the other.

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
        pages = PageReading(readers, stopped, ShopStore(database))
        for area, home_types, asked in visits:
            for name, index in indexes.items():
                if name in stopped or name not in asked:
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
        pages.read_shops_due(clock())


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
        self._must_look_up = False  # also when no area waits
        self._worker = Worker("collecting", self._step, on_fault=self._fail, on_rest=lambda: self.on_done())
        self._waiting: dict[Area, Visit] = {}
        self._reading: Visit | None = None
        # The sources that failed, with the reason. They get no requests until the user asks.
        self._stopped: dict[str, SourceError] = {}
        self.on_done: Callable[[], None] = lambda: None
        """Called after each time that the collector has worked."""
        self.activity: Activity | None = None
        self.checking: Checking | None = None
        """How far the questions about the places of the homes are, while they run."""
        self.problem: Sentence | None = None
        """Why the last round could not start or continue, apart from the errors of a source."""
        self.register_problem: Sentence | None = None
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
        return self._worker.is_working

    def collect_all(self, wanted: Wanted) -> None:
        """Collect all these areas, because the user asked for it. Sources that failed get a new chance."""
        self._stopped.clear()
        self._add(self._visits(wanted, lambda _index, _area: True))

    def collect_due(self, wanted: Wanted) -> None:
        """Collect the areas that an index has not read for FRESH_FOR, or not with all these home types.

        It asks only the indexes that are due, so one that is down does not make the others read more often.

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

        self._add(self._visits(wanted, is_due), start=self._registers is not None)

    def collect_new(self, wanted: Wanted) -> None:
        """Collect the areas that nobody has tried yet, or not with all these home types.

        The page calls this after every change of a search. So an area that failed waits for the user, and so
        do all areas of a source that failed.
        """
        self._add(self._untried(wanted))

    def look_up(self) -> None:
        """Look up the homes and borders that wait for a register."""
        self._add([], start=self._registers is not None)

    def untried(self, wanted: Wanted) -> list[Area]:
        """The areas that `collect_new` would collect."""
        return [visit.area for visit in self._untried(wanted)]

    def _untried(self, wanted: Wanted) -> list[Visit]:
        results = self._runs.results()

        def is_untried(source: str, area: Area) -> bool:
            result = results.get((source, area))
            return result is None or not wanted[area] <= result.home_types

        return self._visits(wanted, is_untried)

    def _visits(self, wanted: Wanted, needs: Callable[[str, Area], bool]) -> list[Visit]:
        """The areas that need an index which has not failed, each with those indexes."""
        usable = [name for name in self._sources.indexes if name not in self._stopped]
        visits = (
            Visit(area, home_types, frozenset(name for name in usable if needs(name, area)))
            for area, home_types in wanted.items()
        )
        return [visit for visit in visits if visit.indexes]

    def wait(self, seconds: float) -> None:
        """Wait until all work is done. For tests."""
        self._worker.wait(seconds)

    def _add(self, visits: Iterable[Visit], *, start: bool = False) -> None:
        """`start` also starts the work when no area waits."""
        with self._lock:
            for visit in sorted(visits, key=lambda one: str(one.area)):
                area = visit.area
                if not (self._reading and self._reading.area == area and self._reading.holds(visit)):
                    self._waiting[area] = visit.with_(self._waiting.get(area, visit))
            # A round that runs now looks things up at its end, so it needs no second one.
            self._must_look_up |= start and not self.is_running
            has_work = self._must_look_up or bool(self._waiting)
        if has_work:
            self._worker.wake()

    def _step(self) -> bool:
        with self._lock:
            has_work, self._must_look_up = self._must_look_up or bool(self._waiting), False
        if not has_work:
            return False
        problem = None
        self._look_up()  # Before the round, so that a new region has its border on the map at once.
        if self._waiting:
            problem = self._run_round()
            self._look_up()
        self.activity = None
        self._look_up_sites()
        self._end(problem)
        return bool(self._waiting)

    def _end(self, problem: Sentence | None) -> None:
        with self._lock:
            self.activity, self.checking, self._reading = None, None, None
            self.problem = problem
            if problem:
                self._waiting.clear()

    def _fail(self, error: Exception) -> None:
        self._end(in_words(TextKey.ERROR_COLLECTING_FAULT, error))

    def _run_round(self) -> Sentence | None:
        try:
            for _ in collect_round(
                self._sources, self._next_areas(), self._database, self._report, self._stopped, self._clock
            ):
                pass
        except AlreadyCollecting as error:
            return unkeyed(str(error))
        except Exception as error:
            logging.getLogger(__name__).exception("collecting stopped")
            return in_words(TextKey.ERROR_COLLECTING_FAULT, error)
        return None

    def _look_up(self) -> None:
        if self._registers is None:
            return
        try:
            self.register_problem = look_up_all(self._registers, self._database, self._clock)
            combine_homes(self._database, self._clock)
        except Exception as error:
            logging.getLogger(__name__).exception("looking up in the registers stopped")
            self.register_problem = in_words(TextKey.ERROR_ADDRESSES_FAULT, error)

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
            self.register_problem = in_words(TextKey.ERROR_PLACES_FAULT, error)

    def _next_areas(self) -> Iterator[Visit]:
        """The waiting areas, also those that arrive during the round."""
        while True:
            with self._lock:
                self._reading = next(iter(self._waiting.values()), None)
                if self._reading is None:
                    return
                del self._waiting[self._reading.area]
                reading = self._reading
            yield reading

    def _report(self, activity: Activity) -> None:
        self.activity = activity
