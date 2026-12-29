"""Routes on this computer, with the route planner Valhalla: https://valhalla.github.io/valhalla/"""

from __future__ import annotations

import os
import threading
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from enum import StrEnum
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
        questions = [
            {
                "locations": [_location(start), _location(end)],
                "costing": _COSTING[mode],
                "costing_options": {"bicycle": {"bicycle_type": "City", "cycling_speed": bike_speed}},
                "directions_type": "none",
                "units": "kilometers",
            }
            for start, end in pairs
        ]
        return list(self._threads.map(self._leg, questions))

    def _leg(self, question: dict[str, Any]) -> Leg | None:
        try:
            found = self._own.planner.route(question)["trip"]["summary"]
        except ValhallaError as error:
            if error.code in _NO_ROUTE:
                return None
            raise
        return Leg(found["time"] / 60, found["length"], found["has_ferry"])


def _location(point: Point) -> dict[str, float | int]:
    longitude, latitude = point
    return {"lat": latitude, "lon": longitude, "search_cutoff": _OFF_THE_ROAD}
