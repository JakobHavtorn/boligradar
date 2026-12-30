"""Calculates distances and trips in the background, and gives what it has."""

from __future__ import annotations

import contextlib
import logging
import threading
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from itertools import pairwise
from types import MappingProxyType
from typing import NamedTuple

from boligradar.app.road_store import OpenNetwork, Roads
from boligradar.model import Home, PlaceKind, Point, Travel
from boligradar.travel.explain import Explained, Explainer
from boligradar.travel.faults import left_out
from boligradar.travel.nearest import Nearest, nearest
from boligradar.travel.places import Place, Places
from boligradar.travel.router import Mode
from boligradar.travel.trips import CannotPlan, Choice, Planner, Week, legs_for

NO_NETWORK = "the road network is not on this computer"
NO_POSITION = "we do not know where the home is"
WAITS = "being calculated"
FAILED = "it could not be calculated"
_AT_ONCE = 25  # homes between two looks at the progress
_MOST_WEEKS = 20_000  # that we remember


class Progress(NamedTuple):
    """In homes."""

    done: int
    total: int


class Journeys(NamedTuple):
    """How far a home is from everything. A text is the reason why we do not know it."""

    near: Nearest | str
    week: Week | str | None  # None for a search without trips

    @property
    def follows(self) -> bool:
        """Whether something is still being calculated."""
        return WAITS in (self.near, self.week)


def start_of(home: Home) -> Point | None:
    position = home.position
    return (position.longitude, position.latitude) if position else None


def with_district(home: Home, travel: Travel, choice: Choice, places: Places) -> Choice:
    """The choice of the user, with the school of the district for each place that asks for it.

    The district for the youngest grades counts, because it comes first. A school that we cannot find on the
    map is left out, and its trips are then unknown.
    """
    start, about = start_of(home), home.surroundings.school_district
    districts = about.found.districts if about and about.found else ()
    added = {}
    for place in travel.places:
        if place.in_district and place.name not in choice and start and districts:
            found = places.named(PlaceKind.SCHOOL, start, districts[0].school)
            if found:
                added[place.name] = found
    return {**choice, **added}


class _Task(NamedTuple):
    start: Point
    travel: Travel | None  # None when only the nearest places are missing
    choice: tuple[tuple[str, Place], ...] = ()  # the places that the user chose for this home


@dataclass
class _InUse:
    """One network, with what we know beside its file.

    A calculation keeps the one that it began with. So a late result of an old network goes away with it.
    """

    network: OpenNetwork
    failed: set[_Task] = field(default_factory=set)
    weeks: dict[_Task, Week | str] = field(default_factory=dict)


class TravelDesk:
    def __init__(self, roads: Roads) -> None:
        self._roads = roads
        self._lock = threading.Lock()
        # By the search that asks and the home. So a newer version of a search takes the place of the old one.
        self._waiting: dict[tuple[int | None, Point], _Task] = {}
        self._done = 0  # since the last time that nothing waited
        self._answered = 0  # since the program started
        self._thread: threading.Thread | None = None
        self._used: _InUse | None = None

    @property
    def progress(self) -> Progress | None:
        """None when nothing waits."""
        with self._lock:
            if not self._waiting:
                return None
            return Progress(self._done, self._done + len(self._waiting))

    @property
    def answered(self) -> int:
        """How many homes have got their answer. Take it before you look, for `progress_since`."""
        with self._lock:
            return self._answered

    def progress_since(self, answered: int) -> Progress | None:
        """None when nothing waits, and nothing got its answer since `answered`.

        A look can say "being calculated" just before the last answer comes. Then somebody must look again.
        """
        news = self.answered - answered
        return self.progress or (Progress(news, news) if news else None)

    def look(
        self,
        homes: Iterable[Home],
        travel: Travel,
        search_id: int | None = None,
        choices: Mapping[int, Choice] = MappingProxyType({}),
    ) -> dict[int, Journeys]:
        """What we know for each home. What is missing is then calculated.

        `choices` has the places that the user chose, by home.
        """
        used, has_trips = self._open(), bool(travel.trips)
        found: dict[int, Journeys] = {}
        missing: list[_Task] = []
        for home in homes:
            start = start_of(home)
            if used is None or start is None:
                why = NO_NETWORK if used is None else NO_POSITION
                found[home.id] = Journeys(why, why if has_trips else None)
                continue
            own = with_district(home, travel, choices.get(home.id, {}), used.network.places)
            choice = tuple(sorted(own.items())) if has_trips else ()
            task = _Task(start, travel if has_trips else None, choice)
            found[home.id] = self._know(used, task)
            if found[home.id].follows:
                missing.append(task)
        self._calculate(missing, search_id)
        return found

    def by_bike(self, home: Home, places: Nearest, travel: Travel) -> dict[PlaceKind, float]:
        """The minutes by bike to these places. Only for one home, because it calculates them now."""
        used, start = self._open(), start_of(home)
        walked = [(kind, place.point) for kind, place in places.items() if place and place.point]
        if used is None or start is None:
            return {}
        speed = float(travel.bike_speed)
        with left_out("the ways by bike"):
            legs = used.network.router.legs([(start, point) for _, point in walked], Mode.BIKE, speed)
            return {kind: leg.minutes for (kind, _), leg in zip(walked, legs, strict=True) if leg}
        return {}

    def explain(self, home: Home, travel: Travel, choice: Choice) -> Explained | None:
        """How the week of one home comes about. None when we do not know it yet."""
        used, start = self._open(), start_of(home)
        near = used.network.answers.nearest(start) if used and start else None
        if not (used and start and near and travel.trips):
            return None
        network = used.network
        known = network.answers.legs
        explainer = Explainer(
            travel,
            start,
            near,
            network.places,
            network.router,
            known,
            timetables=bool(network.info.timetables),
        )
        with left_out("the trips of a home"), contextlib.suppress(CannotPlan):
            return explainer.explain(with_district(home, travel, choice, network.places))
        return None

    def lines(self, home: Home, travel: Travel, choice: Choice) -> list[tuple[Mode, list[Point]]]:
        """The routes of the trips of one home, to draw them."""
        used, explained = self._open(), self.explain(home, travel, choice)
        if used is None or explained is None:
            return []
        speed = float(travel.bike_speed)
        legs = {
            (*pair, trip.journey.way.mode, trip.journey.way.leaves): None
            for trip in explained.trips
            if trip.journey.way
            for pair in pairwise(trip.journey.stops)
        }
        lines = []
        for start, end, mode, leaves in legs:
            with left_out("the line of a route"):
                lines.append((mode, used.network.router.line(start, end, mode, speed, leaves)))
        return lines

    def wait(self, timeout: float) -> None:
        """Until nothing waits. For tests."""
        if thread := self._thread:
            thread.join(timeout)

    def _open(self) -> _InUse | None:
        network = self._roads.network()
        with self._lock:
            if network is not (self._used and self._used.network):
                self._used = network and _InUse(network)
            return self._used

    def _know(self, used: _InUse, task: _Task) -> Journeys:
        near = used.network.answers.nearest(task.start)
        if near is None:
            state = FAILED if _Task(task.start, None) in used.failed else WAITS
            return Journeys(state, state if task.travel else None)
        if task.travel is None:
            return Journeys(near, None)
        if task in used.failed:
            return Journeys(near, FAILED)
        return Journeys(near, self._week(used, task, near) or WAITS)

    def _week(self, used: _InUse, task: _Task, near: Nearest) -> Week | str | None:
        """None when a leg is missing."""
        week, network = used.weeks.get(task), used.network
        if week is None and task.travel:
            try:
                planner = _planner(network, task, near)
                if planner.missing(network.answers.legs):
                    return None
                week = planner.week(network.answers.legs)
            except CannotPlan as problem:
                week = str(problem)
            if len(used.weeks) >= _MOST_WEEKS:
                used.weeks = {}
            used.weeks[task] = week
        return week

    def _calculate(self, tasks: list[_Task], search_id: int | None) -> None:
        with self._lock:
            self._waiting |= {(search_id, task.start): task for task in tasks}
            if self._waiting and self._thread is None:
                self._thread = threading.Thread(target=self._work, name="travel", daemon=True)
                self._thread.start()

    def _work(self) -> None:
        while True:
            used = self._open()
            with self._lock:
                batch = dict(list(self._waiting.items())[:_AT_ONCE])
                if used is None or not batch:
                    self._waiting.clear()
                    self._done, self._thread = 0, None
                    return
            self._answer(used, list(batch.values()))
            with self._lock:
                for key, task in batch.items():
                    if self._waiting.get(key) == task:  # The search can have changed meanwhile.
                        del self._waiting[key]
                        self._done += 1
                self._answered += len(batch)

    def _answer(self, used: _InUse, tasks: list[_Task]) -> None:
        """Calculate for these homes. One that causes a fault does not take the others with it."""
        try:
            _find_nearest(used.network, tasks)
        except Exception:
            self._split(used, tasks, _Task(tasks[0].start, None))
            return
        try:
            _find_legs(used.network, tasks)
        except Exception:
            self._split(used, tasks, tasks[0])

    def _split(self, used: _InUse, tasks: list[_Task], faulty: _Task) -> None:
        if len(tasks) > 1:
            middle = len(tasks) // 2
            self._answer(used, tasks[:middle])
            self._answer(used, tasks[middle:])
            return
        # The files of a network go away when a newer one comes. The page then asks again.
        logging.getLogger(__name__).exception("cannot calculate distances")
        used.failed.add(faulty)


def _find_nearest(network: OpenNetwork, tasks: Iterable[_Task]) -> None:
    starts = [start for start in {task.start for task in tasks} if network.answers.nearest(start) is None]
    if starts:
        found = nearest(starts, network.places, network.router)
        network.answers.add_nearest(dict(zip(starts, found, strict=True)))


def _find_legs(network: OpenNetwork, tasks: Iterable[_Task]) -> None:
    planners = []
    for task in tasks:
        near = network.answers.nearest(task.start)
        if task.travel and near:
            with contextlib.suppress(CannotPlan):
                planners.append(_planner(network, task, near))
    network.answers.add_legs(legs_for(planners, network.answers.legs, network.router))


def _planner(network: OpenNetwork, task: _Task, near: Nearest) -> Planner:
    assert task.travel is not None
    return Planner(
        task.travel,
        task.start,
        near,
        network.places,
        dict(task.choice),
        timetables=bool(network.info.timetables),
    )
