"""Calculates distances and trips in the background, and gives what it has."""

from __future__ import annotations

import contextlib
import logging
import threading
from collections.abc import Iterable, Mapping
from itertools import pairwise
from types import MappingProxyType
from typing import NamedTuple

from boligradar.app.road_store import OpenNetwork, Roads
from boligradar.model import Home, PlaceKind, Point, Travel
from boligradar.travel.explain import Explained, Explainer
from boligradar.travel.nearest import Nearest, nearest
from boligradar.travel.places import Place
from boligradar.travel.router import Mode
from boligradar.travel.trips import Choice, NoPlace, Planner, Week, legs_for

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


class _Task(NamedTuple):
    start: Point
    travel: Travel | None  # None when only the nearest places are missing
    choice: tuple[tuple[str, Place], ...] = ()  # the places that the user chose for this home


class TravelDesk:
    def __init__(self, roads: Roads) -> None:
        self._roads = roads
        self._lock = threading.Lock()
        # By the search that asks and the home. So a newer version of a search takes the place of the old one.
        self._waiting: dict[tuple[int | None, Point], _Task] = {}
        self._done = 0  # since the last time that nothing waited
        self._thread: threading.Thread | None = None
        # What we know with one network, beside what is in its file.
        self._network: OpenNetwork | None = None
        self._failed: set[_Task] = set()
        self._weeks: dict[_Task, Week | str] = {}

    @property
    def progress(self) -> Progress | None:
        """None when nothing waits."""
        with self._lock:
            if not self._waiting:
                return None
            return Progress(self._done, self._done + len(self._waiting))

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
        network, has_trips = self._open(), bool(travel.trips)
        found: dict[int, Journeys] = {}
        missing: list[_Task] = []
        for home in homes:
            start = start_of(home)
            if network is None or start is None:
                why = NO_NETWORK if network is None else NO_POSITION
                found[home.id] = Journeys(why, why if has_trips else None)
                continue
            choice = tuple(sorted(choices.get(home.id, {}).items())) if has_trips else ()
            task = _Task(start, travel if has_trips else None, choice)
            found[home.id] = self._know(network, task)
            if found[home.id].follows:
                missing.append(task)
        self._calculate(missing, search_id)
        return found

    def by_bike(self, home: Home, places: Nearest, travel: Travel) -> dict[PlaceKind, float]:
        """The minutes by bike to these places. Only for one home, because it calculates them now."""
        network, start = self._open(), start_of(home)
        walked = [(kind, place.point) for kind, place in places.items() if place and place.point]
        if network is None or start is None:
            return {}
        speed = float(travel.bike_speed)
        legs = network.router.legs([(start, point) for _, point in walked], Mode.BIKE, speed)
        return {kind: leg.minutes for (kind, _), leg in zip(walked, legs, strict=True) if leg}

    def explain(self, home: Home, travel: Travel, choice: Choice) -> Explained | None:
        """How the week of one home comes about. None when we do not know it yet."""
        network, start = self._open(), start_of(home)
        near = network.answers.nearest(start) if network and start else None
        if not (network and start and near and travel.trips):
            return None
        known = network.answers.legs
        explainer = Explainer(travel, start, near, network.places, network.router, known)
        try:
            return explainer.explain(choice)
        except NoPlace:
            return None

    def lines(self, home: Home, travel: Travel, choice: Choice) -> list[tuple[Mode, list[Point]]]:
        """The routes of the trips of one home, to draw them."""
        network, explained = self._open(), self.explain(home, travel, choice)
        if network is None or explained is None:
            return []
        speed = float(travel.bike_speed)
        legs = {
            (*pair, trip.journey.way.mode): None
            for trip in explained.trips
            if trip.journey.way
            for pair in pairwise(trip.journey.stops)
        }
        return [(mode, network.router.line(start, end, mode, speed)) for start, end, mode in legs]

    def wait(self, timeout: float) -> None:
        """Until nothing waits. For tests."""
        if thread := self._thread:
            thread.join(timeout)

    def _open(self) -> OpenNetwork | None:
        network = self._roads.network()
        with self._lock:
            if network is not self._network:
                self._network, self._failed, self._weeks = network, set(), {}
        return network

    def _know(self, network: OpenNetwork, task: _Task) -> Journeys:
        near = network.answers.nearest(task.start)
        if near is None:
            state = FAILED if _Task(task.start, None) in self._failed else WAITS
            return Journeys(state, state if task.travel else None)
        if task.travel is None:
            return Journeys(near, None)
        if task in self._failed:
            return Journeys(near, FAILED)
        return Journeys(near, self._week(network, task, near) or WAITS)

    def _week(self, network: OpenNetwork, task: _Task, near: Nearest) -> Week | str | None:
        """None when a leg is missing."""
        week = self._weeks.get(task)
        if week is None and task.travel:
            try:
                planner = _planner(network, task, near)
                if planner.missing(network.answers.legs):
                    return None
                week = planner.week(network.answers.legs)
            except NoPlace as problem:
                week = str(problem)
            if len(self._weeks) >= _MOST_WEEKS:
                self._weeks = {}
            self._weeks[task] = week
        return week

    def _calculate(self, tasks: list[_Task], search_id: int | None) -> None:
        with self._lock:
            self._waiting |= {(search_id, task.start): task for task in tasks}
            if self._waiting and self._thread is None:
                self._thread = threading.Thread(target=self._work, name="travel", daemon=True)
                self._thread.start()

    def _work(self) -> None:
        while True:
            network = self._open()
            with self._lock:
                batch = dict(list(self._waiting.items())[:_AT_ONCE])
                if network is None or not batch:
                    self._waiting.clear()
                    self._done, self._thread = 0, None
                    return
            self._answer(network, list(batch.values()))
            with self._lock:
                for key, task in batch.items():
                    if self._waiting.get(key) == task:  # The search can have changed meanwhile.
                        del self._waiting[key]
                        self._done += 1

    def _answer(self, network: OpenNetwork, tasks: list[_Task]) -> None:
        """Calculate for these homes. One that causes a fault does not take the others with it."""
        try:
            _find_nearest(network, tasks)
        except Exception:
            self._split(network, tasks, _Task(tasks[0].start, None))
            return
        try:
            _find_legs(network, tasks)
        except Exception:
            self._split(network, tasks, tasks[0])

    def _split(self, network: OpenNetwork, tasks: list[_Task], faulty: _Task) -> None:
        if len(tasks) > 1:
            middle = len(tasks) // 2
            self._answer(network, tasks[:middle])
            self._answer(network, tasks[middle:])
            return
        # The files of a network go away when a newer one comes. The page then asks again.
        logging.getLogger(__name__).exception("cannot calculate distances")
        self._failed.add(faulty)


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
            with contextlib.suppress(NoPlace):
                planners.append(_planner(network, task, near))
    network.answers.add_legs(legs_for(planners, network.answers.legs, network.router))


def _planner(network: OpenNetwork, task: _Task, near: Nearest) -> Planner:
    assert task.travel is not None
    return Planner(task.travel, task.start, near, network.places, dict(task.choice))
