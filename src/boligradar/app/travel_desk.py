"""Calculates in the background how far homes are from places, and gives what it has."""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterable
from typing import NamedTuple

from boligradar.app.road_store import OpenNetwork, Roads
from boligradar.model import Home, PlaceKind, Point
from boligradar.travel.nearest import Nearest, nearest
from boligradar.travel.router import Mode

NO_NETWORK = "the road network is not on this computer"
NO_POSITION = "we do not know where the home is"
WAITS = "being calculated"
FAILED = "it could not be calculated"
BIKE_SPEED = 18.0  # km/h on a flat road
_AT_ONCE = 50  # homes between two looks at the progress


class Progress(NamedTuple):
    done: int
    total: int


def start_of(home: Home) -> Point | None:
    position = home.position
    return (position.longitude, position.latitude) if position else None


class TravelDesk:
    def __init__(self, roads: Roads) -> None:
        self._roads = roads
        self._lock = threading.Lock()
        self._waiting: dict[Point, None] = {}  # in the order in which someone asked
        self._done = 0  # since the last time that nothing waited
        self._answered = 0  # since the program started
        self._failed: set[Point] = set()  # with the present network
        self._thread: threading.Thread | None = None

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

    def nearest(self, homes: Iterable[Home]) -> dict[int, Nearest | str]:
        """The nearest places of each home, or why we have none. What is missing is then calculated."""
        network = self._roads.network()
        if network is None:
            return {home.id: NO_NETWORK for home in homes}
        found: dict[int, Nearest | str] = {}
        missing = []
        for home in homes:
            start = start_of(home)
            if start is None:
                found[home.id] = NO_POSITION
            elif answer := network.answers.nearest(start):
                found[home.id] = answer
            elif start in self._failed:
                found[home.id] = FAILED
            else:
                found[home.id] = WAITS
                missing.append(start)
        self._calculate(missing)
        return found

    def by_bike(self, home: Home, places: Nearest) -> dict[PlaceKind, float]:
        """The minutes by bike to these places. Only for one home, because it calculates them now."""
        network, start = self._roads.network(), start_of(home)
        walked = [(kind, place.point) for kind, place in places.items() if place and place.point]
        if network is None or start is None:
            return {}
        legs = network.router.legs([(start, point) for _, point in walked], Mode.BIKE, BIKE_SPEED)
        return {kind: leg.minutes for (kind, _), leg in zip(walked, legs, strict=True) if leg}

    def wait(self, timeout: float) -> None:
        """Until nothing waits. For tests."""
        if thread := self._thread:
            thread.join(timeout)

    def _calculate(self, starts: list[Point]) -> None:
        with self._lock:
            self._waiting.update(dict.fromkeys(starts))
            if self._waiting and self._thread is None:
                self._thread = threading.Thread(target=self._work, name="travel", daemon=True)
                self._thread.start()

    def _work(self) -> None:
        used: OpenNetwork | None = None
        while True:
            network = self._roads.network()
            if network is not used:
                used, self._failed = network, set()
            with self._lock:
                batch = list(self._waiting)[:_AT_ONCE]
                if network is None or not batch:
                    self._waiting.clear()
                    self._done, self._thread = 0, None
                    return
            self._answer(network, batch)
            with self._lock:
                for start in batch:
                    del self._waiting[start]
                self._done += len(batch)
                self._answered += len(batch)

    def _answer(self, network: OpenNetwork, starts: list[Point]) -> None:
        """Calculate for these homes. One that causes a fault does not take the others with it."""
        try:
            found = nearest(starts, network.places, network.router)
            network.answers.add_nearest(dict(zip(starts, found, strict=True)))
        except Exception:
            if len(starts) > 1:
                middle = len(starts) // 2
                self._answer(network, starts[:middle])
                self._answer(network, starts[middle:])
                return
            # The files of a network go away when a newer one comes. The page then asks again.
            logging.getLogger(__name__).exception("cannot calculate distances")
            self._failed.add(starts[0])
