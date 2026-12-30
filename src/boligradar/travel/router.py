"""Routes on this computer, with the route planner Valhalla: https://valhalla.github.io/valhalla/"""

from __future__ import annotations

import os
import threading
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta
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
_MINUTE = timedelta(minutes=1)  # how exact the time to leave by public transport is


class Mode(StrEnum):
    BIKE = "bike"
    CAR = "car"
    WALK = "walk"
    TRANSIT = "transit"  # public transport, with the walks to and from it


_COSTING = {Mode.BIKE: "bicycle", Mode.CAR: "auto", Mode.WALK: "pedestrian", Mode.TRANSIT: "multimodal"}


class Leg(NamedTuple):
    minutes: float  # with the time on a ferry, but without the wait for it
    km: float
    ferry: bool = False
    leaves: time | None = None  # by public transport: the last time to leave that arrives in time
    walk_only: bool = False  # by public transport: no line is faster than the walk


class Router(Protocol):
    def legs(
        self,
        pairs: Iterable[tuple[Point, Point]],
        mode: Mode,
        bike_speed: float,
        arrive_by: time | None = None,
    ) -> list[Leg | None]:
        """The leg from the first to the second point of each pair. None when there is no route.

        `bike_speed` is that of the person on a flat road, in km/h. `arrive_by` is for public transport: the
        time to arrive on the normal weekday of the timetables. The leg starts at the last time to leave.
        """
        ...

    def line(
        self, start: Point, end: Point, mode: Mode, bike_speed: float, leaves: time | None = None
    ) -> list[Point]:
        """The points of a leg, to draw it on a map. Empty when there is no route.

        `leaves` is for public transport: the time to leave on the normal weekday of the timetables.
        """
        ...


class ValhallaRouter:
    """Asks for one route at a time.

    Valhalla can also give a matrix of many times at once, which is faster. But its times are not those of
    the routes: they can be some minutes off, or missing.
    """

    def __init__(self, tiles: Path, weekday: date | None = None) -> None:
        """`weekday` is the day of the timetables that public transport uses. None without timetables."""
        self._weekday = weekday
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

    def legs(
        self,
        pairs: Iterable[tuple[Point, Point]],
        mode: Mode,
        bike_speed: float,
        arrive_by: time | None = None,
    ) -> list[Leg | None]:
        if mode is Mode.TRANSIT:
            if self._weekday is None or arrive_by is None:
                raise ValueError("Public transport needs timetables and a time to arrive.")
            target = datetime.combine(self._weekday, arrive_by)
            return list(self._threads.map(lambda pair: self._transit_leg(pair[0], pair[1], target), pairs))
        questions = [_question(start, end, mode, bike_speed) for start, end in pairs]
        return list(self._threads.map(self._leg, questions))

    def _transit_leg(self, start: Point, end: Point, target: datetime) -> Leg | None:
        """The leg that leaves last and still arrives by `target`.

        Valhalla plans only from a time to leave, and counts the wait at the first stop. Who leaves later
        arrives at the same time or later. So we halve the minutes between a time that arrives in time, the
        walk, and one that does not, until one minute is left.
        """
        walk = self._route(_question(start, end, Mode.WALK, ANY_BIKE))
        if walk is None:
            return None
        walking = timedelta(seconds=walk["summary"]["time"])
        early, late = target - walking, target  # Who leaves at `target` arrives too late.
        best: Leg | None = None
        while late - early > _MINUTE:
            leave = early + (late - early) / 2
            trip = self._route(_question(start, end, Mode.TRANSIT, ANY_BIKE, leave))
            if trip is None or leave + timedelta(seconds=trip["summary"]["time"]) > target:
                late = leave
                continue
            early = leave
            if _rides(trip):
                # Down to the minute, so that the leg before can ask for this time again.
                left = leave.replace(second=0, microsecond=0)
                arrived = leave + timedelta(seconds=trip["summary"]["time"])
                summary = trip["summary"]
                minutes = (arrived - left).total_seconds() / 60
                best = Leg(minutes, summary["length"], summary["has_ferry"], left.time())
        on_foot = walking.total_seconds() / 60
        if best is None or best.minutes >= on_foot:
            left = (target - walking).replace(second=0, microsecond=0)
            return Leg(on_foot, walk["summary"]["length"], leaves=left.time(), walk_only=True)
        return best

    def line(
        self, start: Point, end: Point, mode: Mode, bike_speed: float, leaves: time | None = None
    ) -> list[Point]:
        leave = None
        if mode is Mode.TRANSIT:
            if self._weekday is None or leaves is None:
                return []
            leave = datetime.combine(self._weekday, leaves)
        trip = self._threads.submit(self._route, _question(start, end, mode, bike_speed, leave)).result()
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


def _question(
    start: Point, end: Point, mode: Mode, bike_speed: float, leave: datetime | None = None
) -> dict[str, Any]:
    question: dict[str, Any] = {
        "locations": [_location(start), _location(end)],
        "costing": _COSTING[mode],
        "costing_options": {"bicycle": {"bicycle_type": "City", "cycling_speed": bike_speed}},
        "directions_type": "maneuvers" if leave else "none",
        "units": "kilometers",
    }
    if leave:
        question["date_time"] = {"type": 1, "value": leave.strftime("%Y-%m-%dT%H:%M")}
    return question


def _rides(trip: dict[str, Any]) -> bool:
    """Whether the trip takes a line, and is not only a walk."""
    return any(one.get("travel_mode") == "transit" for leg in trip["legs"] for one in leg["maneuvers"])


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
