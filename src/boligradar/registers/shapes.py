"""Reads and writes shapes in WKT, the text form that the registers use. All points are in metres."""

from __future__ import annotations

import re
from collections.abc import Iterable
from itertools import pairwise
from math import hypot

type Metres = tuple[float, float]  # easting and northing
type Ring = list[Metres]

_NUMBER = r"-?\d+(?:\.\d+)?"
_POINT = re.compile(rf"POINT\s*(?:Z\s*)?\(\s*({_NUMBER})\s+({_NUMBER})[^)]*\)")


def point_of(text: str) -> Metres:
    """Raises ValueError when the text is not one point."""
    found = _POINT.fullmatch(text.strip())
    if found is None:
        raise ValueError("not a point")
    return float(found[1]), float(found[2])


def polygons_of(text: str) -> list[list[Ring]]:
    """The polygons of a POLYGON or a MULTIPOLYGON. Each has an outer ring, and then its holes.

    Raises ValueError when the text is another shape.
    """
    kind, _, body = text.partition("(")
    if kind.split() not in (["POLYGON"], ["MULTIPOLYGON"]) or not body:
        raise ValueError("not an area")
    # Only rings have numbers directly inside their brackets, and "))" ends a polygon.
    return [
        [_ring(ring) for ring in re.findall(r"\(([^()]+)\)", f"({part})")]
        for part in re.split(r"\)\s*\)\s*,", body)
        if re.search(r"\d", part)
    ]


def _ring(text: str) -> Ring:
    points = [point.split() for point in text.split(",")]
    return [(float(point[0]), float(point[1])) for point in points]


def distance_to(point: Metres, polygons: Iterable[list[Ring]]) -> float:
    """The distance in metres from the point to the nearest polygon. It is 0 inside one."""
    nearest = float("inf")
    for rings in polygons:
        # Inside an odd number of rings is inside the polygon, and not in one of its holes.
        if sum(_is_inside(point, ring) for ring in rings) % 2:
            return 0
        nearest = min(nearest, *(_to_line(point, a, b) for ring in rings for a, b in pairwise(ring)))
    return nearest


def _is_inside(point: Metres, ring: Ring) -> bool:
    east, north = point
    crossed = False
    for (x, y), (next_x, next_y) in pairwise(ring):
        if (y > north) != (next_y > north) and east < x + (north - y) / (next_y - y) * (next_x - x):
            crossed = not crossed
    return crossed


def _to_line(point: Metres, start: Metres, end: Metres) -> float:
    (x, y), (east, north) = start, (end[0] - start[0], end[1] - start[1])
    length = east * east + north * north
    along = ((point[0] - x) * east + (point[1] - y) * north) / length if length else 0
    along = min(1, max(0, along))
    return hypot(point[0] - x - along * east, point[1] - y - along * north)


def polygon_text(rings: Iterable[Iterable[Metres]]) -> str:
    written = ", ".join(f"({', '.join(f'{east} {north}' for east, north in ring)})" for ring in rings)
    return f"POLYGON({written})"


def simplified(ring: Ring, tolerance: float) -> Ring:
    """The ring without the points that lie within `tolerance` metres of the line without them.

    This is the method of Douglas and Peucker. A ring that is smaller than the tolerance becomes empty.
    """
    # The ring starts and ends at the same point, so the farthest point from it gives two real lines.
    start = ring[0]
    middle = max(range(len(ring)), key=lambda n: hypot(ring[n][0] - start[0], ring[n][1] - start[1]))
    keep = {0, middle, len(ring) - 1}
    parts = [(0, middle), (middle, len(ring) - 1)]
    while parts:
        first, last = parts.pop()
        between = range(first + 1, last)
        if not between:
            continue
        farthest = max(between, key=lambda n: _distance(ring[n], ring[first], ring[last]))
        if _distance(ring[farthest], ring[first], ring[last]) > tolerance:
            keep.add(farthest)
            parts += [(first, farthest), (farthest, last)]
    return [ring[n] for n in sorted(keep)] if len(keep) > 3 else []


def _distance(point: Metres, start: Metres, end: Metres) -> float:
    """From a point to the line between two others."""
    east, north = end[0] - start[0], end[1] - start[1]
    length = east**2 + north**2
    along = ((point[0] - start[0]) * east + (point[1] - start[1]) * north) / length if length else 0.0
    along = min(1.0, max(0.0, along))
    return hypot(point[0] - start[0] - along * east, point[1] - start[1] - along * north)
