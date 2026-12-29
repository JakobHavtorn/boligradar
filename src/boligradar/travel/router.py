"""Routes on this computer, with the route planner Valhalla: https://valhalla.github.io/valhalla/"""

from __future__ import annotations

import os
import threading
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from enum import StrEnum
from itertools import accumulate
from pathlib import Path
from typing import Any, NamedTuple, Protocol

from valhalla import Actor, ValhallaError
from valhalla.config import get_config

from boligradar.model import Point

_PLANNERS = min(6, os.cpu_count() or 1)
_CACHE = 200_000_000  # bytes for each planner. The default is 1 GB.
_FARTHEST = 1_000_000  # metres. For walks and bikes, the default is less than the length of the country.
# Metres to the nearest road. Valhalla looks 35 km away by default, and leaves that part out of the time.
_OFF_THE_ROAD = 1_000
_NO_ROUTE = {  # https://valhalla.github.io/valhalla/api/turn-by-turn/api-reference/
    154,  # longer than _FARTHEST
    170,  # the two places are on roads that do not meet
    171,  # no road near the place
    442,  # no path
}

ANY_BIKE = 18.0  # The speed of a bike changes nothing for a car or a walk.


class Mode(StrEnum):
    BIKE = "bike"
    CAR = "car"
    WALK = "walk"


_COSTING = {Mode.BIKE: "bicycle", Mode.CAR: "auto", Mode.WALK: "pedestrian"}


class Leg(NamedTuple):
    minutes: float  # with the time on a ferry, but without the wait for it
    km: float
    ferry: bool = False


class Router(Protocol):
    def legs(self, pairs: Iterable[tuple[Point, Point]], mode: Mode, bike_speed: float) -> list[Leg | None]:
        """The leg from the first to the second point of each pair. None when there is no route.

        `bike_speed` is that of the person on a flat road, in km/h.
        """
        ...

    def line(self, start: Point, end: Point, mode: Mode, bike_speed: float) -> list[Point]:
        """The points of a leg, to draw it on a map. Empty when there is no route."""
        ...


class ValhallaRouter:
    """Asks for one route at a time.

    Valhalla can also give a matrix of many times at once, which is faster. But its times are not those of
    the routes: they can be some minutes off, or missing.
    """

    def __init__(self, tiles: Path) -> None:
        self._config = get_config(tile_extract="", tile_dir=tiles)
        self._config["mjolnir"]["max_cache_size"] = _CACHE
        for costing in _COSTING.values():
            self._config["service_limits"][costing]["max_distance"] = _FARTHEST
        Actor(self._config)  # It fails now, and not later, when it cannot use the network.
        # Two threads that use the same planner stop the whole program. So each thread has its own.
        self._own = threading.local()
        self._threads = ThreadPoolExecutor(_PLANNERS, "routes", self._start)

    def _start(self) -> None:
        self._own.planner = Actor(self._config)

    def legs(self, pairs: Iterable[tuple[Point, Point]], mode: Mode, bike_speed: float) -> list[Leg | None]:
        questions = [_question(start, end, mode, bike_speed) for start, end in pairs]
        return list(self._threads.map(self._leg, questions))

    def line(self, start: Point, end: Point, mode: Mode, bike_speed: float) -> list[Point]:
        trip = self._threads.submit(self._route, _question(start, end, mode, bike_speed)).result()
        return [point for leg in trip["legs"] for point in read_line(leg["shape"])] if trip else []

    def _leg(self, question: dict[str, Any]) -> Leg | None:
        trip = self._route(question)
        if trip is None:
            return None
        found = trip["summary"]
        return Leg(found["time"] / 60, found["length"], found["has_ferry"])

    def _route(self, question: dict[str, Any]) -> dict[str, Any] | None:
        try:
            trip: dict[str, Any] = self._own.planner.route(question)["trip"]
        except ValhallaError as error:
            if error.code in _NO_ROUTE:
                return None
            raise
        return trip


def _question(start: Point, end: Point, mode: Mode, bike_speed: float) -> dict[str, Any]:
    return {
        "locations": [_location(start), _location(end)],
        "costing": _COSTING[mode],
        "costing_options": {"bicycle": {"bicycle_type": "City", "cycling_speed": bike_speed}},
        "directions_type": "none",
        "units": "kilometers",
    }


def read_line(text: str) -> list[Point]:
    """The points in a line of Valhalla: https://valhalla.github.io/valhalla/decoding/

    Each number is the difference to the last one, in parts of five bits. The lowest part comes first.
    """
    numbers, number, shift = [], 0, 0
    for letter in text:
        part = ord(letter) - 63
        number |= (part & 31) << shift
        shift += 5
        if part < 32:  # the last part
            numbers.append(~(number >> 1) if number & 1 else number >> 1)
            number = shift = 0
    points = zip(accumulate(numbers[::2]), accumulate(numbers[1::2]), strict=True)
    return [(round(east / 1e6, 6), round(north / 1e6, 6)) for north, east in points]


def _location(point: Point) -> dict[str, float | int]:
    longitude, latitude = point
    return {"lat": latitude, "lon": longitude, "search_cutoff": _OFF_THE_ROAD}
