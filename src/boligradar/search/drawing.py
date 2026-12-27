"""The shape of a region that the user drew: repairs it, and tells which points are inside.

A shape is a ring of corners in longitude and latitude. The last corner connects to the first one.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from itertools import pairwise

from boligradar.model import Point

type Shape = tuple[Point, ...]

MOST_CORNERS = 300
_SMALLEST = 1e-6  # about 100 m × 100 m, in square degrees at our latitude
# A hand often crosses its own line where it ends. A loop this small beside the whole is such a slip.
_SLIP = 0.1


class DrawingError(Exception):
    """The drawing cannot be a region. The message is for the user."""


def repair(points: Sequence[Point]) -> Shape:
    """The shape without small loops. Raises `DrawingError` when it is not clear which shape is meant."""
    shape = [point for point, before in zip(points, [None, *points], strict=False) if point != before]
    if len(shape) > 1 and shape[0] == shape[-1]:
        shape.pop()
    if len(shape) > MOST_CORNERS:
        raise DrawingError(f"The drawing has more than {MOST_CORNERS} corners. Draw a simpler shape.")
    while crossing := _first_crossing(shape):
        first, second, point = crossing
        one = [point, *shape[first + 1 : second + 1]]
        other = [point, *shape[second + 1 :], *shape[: first + 1]]
        small, large = sorted((one, other), key=_size)
        if _size(small) > _SLIP * _size(large):
            raise DrawingError("The line crosses itself, so it is not clear what is inside. Draw it again.")
        shape = large
    if len(shape) < 3 or _size(shape) < _SMALLEST:
        raise DrawingError("The drawing is too small. Draw around the whole area.")
    return tuple(shape)


def crosses_itself(shape: Shape) -> bool:
    return _first_crossing(shape) is not None


def is_inside(shape: Shape, point: Point) -> bool:
    """Counts how often a line from the point to the east crosses the edge. Inside, the number is odd."""
    x, y = point
    inside = False
    for (x1, y1), (x2, y2) in pairwise((*shape, shape[0])):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) / (y2 - y1) * (x2 - x1):
            inside = not inside
    return inside


def _size(shape: Sequence[Point]) -> float:
    """The area in square degrees, corrected for how close the meridians are."""
    twice = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in pairwise((*shape, shape[0])))
    return abs(twice) / 2 * math.cos(math.radians(shape[0][1]))


def _first_crossing(shape: Sequence[Point]) -> tuple[int, int, Point] | None:
    """The numbers of two edges that cross, and where. Edges that share a corner do not count."""
    edges = list(pairwise((*shape, shape[0]))) if len(shape) > 3 else []
    for first, one in enumerate(edges):
        for second in range(first + 2, len(edges)):
            if first == 0 and second == len(edges) - 1:
                continue
            if point := _crossing(*one, *edges[second]):
                return first, second, point
    return None


def _crossing(a: Point, b: Point, c: Point, d: Point) -> Point | None:
    rx, ry, sx, sy = b[0] - a[0], b[1] - a[1], d[0] - c[0], d[1] - c[1]
    turn = rx * sy - ry * sx
    if turn == 0:
        return None
    along = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / turn
    across = ((c[0] - a[0]) * ry - (c[1] - a[1]) * rx) / turn
    if 0 <= along <= 1 and 0 <= across <= 1:
        return round(a[0] + along * rx, 6), round(a[1] + along * ry, 6)
    return None
