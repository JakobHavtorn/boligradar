"""The distance in a straight line."""

from __future__ import annotations

import math

from boligradar.model import Point

_EARTH_KM = 6371.0


def distance_km(one: Point, other: Point) -> float:
    (east, north), (other_east, other_north) = (map(math.radians, point) for point in (one, other))
    half = (
        math.sin((other_north - north) / 2) ** 2
        + math.cos(north) * math.cos(other_north) * math.sin((other_east - east) / 2) ** 2
    )
    return 2 * _EARTH_KM * math.asin(math.sqrt(half))
