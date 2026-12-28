"""Calculates distances and trips in the background, and gives what it has."""

from __future__ import annotations

import contextlib
import logging
import threading
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import NamedTuple

from boligradar.app.road_store import OpenNetwork, Roads
from boligradar.model import Home, PlaceKind, Point, Travel
from boligradar.travel.nearest import Nearest, nearest
from boligradar.travel.router import Mode
from boligradar.travel.trips import NoPlace, Planner, Question, Week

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
        self, homes: Iterable[Home], travel: Travel, search_id: int | None = None
    ) -> dict[int, Journeys]:
        """What we know for each home. What is missing is then calculated."""
        used, has_trips = self._open(), bool(travel.trips)
        found: dict[int, Journeys] = {}
        missing: list[_Task] = []
        for home in homes:
            start = start_of(home)
            if used is None or start is None:
                why = NO_NETWORK if used is None else NO_POSITION
                found[home.id] = Journeys(why, why if has_trips else None)
                continue
            found[home.id], task = self._know(used, start, travel if has_trips else None)
            if task:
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
        legs = used.network.router.legs([(start, point) for _, point in walked], Mode.BIKE, speed)
        return {kind: leg.minutes for (kind, _), leg in zip(walked, legs, strict=True) if leg}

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

    def _know(self, used: _InUse, start: Point, travel: Travel | None) -> tuple[Journeys, _Task | None]:
        """What we have for this home, and what is missing."""
        task, near = _Task(start, travel), used.network.answers.nearest(start)
        if near is None:
            state = FAILED if _Task(start, None) in used.failed else WAITS
            return Journeys(state, state if travel else None), task if state is WAITS else None
        if travel is None:
            return Journeys(near, None), None
        if task in used.failed:
            return Journeys(near, FAILED), None
        if week := self._week(used, task, near):
            return Journeys(near, week), None
        return Journeys(near, WAITS), task

    def _week(self, used: _InUse, task: _Task, near: Nearest) -> Week | str | None:
        """None when a leg is missing."""
        week, network = used.weeks.get(task), used.network
        if week is None and task.travel:
            try:
                planner = Planner(task.travel, task.start, near, network.places)
                if planner.missing(network.answers.legs):
                    return None
                week = planner.week(network.answers.legs)
            except NoPlace as problem:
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
            with contextlib.suppress(NoPlace):
                planners.append(Planner(task.travel, task.start, near, network.places))
    known = network.answers.legs
    # An answer can lead to a new question, such as the car when the way by bike is too long.
    while questions := set().union(*(planner.missing(known) for planner in planners)):
        by_way: dict[tuple[Mode, float], list[Question]] = {}
        for question in questions:
            by_way.setdefault((question.mode, question.bike_speed), []).append(question)
        for (mode, speed), same in by_way.items():
            legs = network.router.legs([(one.start, one.end) for one in same], mode, speed or _ANY_SPEED)
            network.answers.add_legs(dict(zip(same, legs, strict=True)))


_ANY_SPEED = 18.0  # The speed of a bike changes nothing for a car or a walk.
