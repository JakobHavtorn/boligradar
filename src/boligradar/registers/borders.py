"""The official borders of postcodes and municipalities, through Bifrost on Dataforsyningen.

They are simplified, so they serve for a map only. Never use them to decide whether a home is inside.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from boligradar.model import Area, AreaKind, Border, Polygon
from boligradar.registers.base import UNEXPECTED_FORM, Answer, Found, NotFound, Unavailable
from boligradar.registers.bifrost import UNREADABLE, Bifrost
from boligradar.registers.coordinates import to_degrees

_DIGITS = 5  # about one metre, which is finer than the simplified borders


class BorderRegister:
    name = "Danmarks Administrative Geografiske Inddeling"
    credit = "Grænser: Klimadatastyrelsen, CC BY 4.0"

    def __init__(self, service: Bifrost) -> None:
        self._service = service

    def lookup(self, questions: Sequence[Area]) -> list[Answer[Border]]:
        """The service gives one border per request. After a fault, the rest is not asked."""
        answers: list[Answer[Border]] = []
        for area in questions:
            before = answers[-1] if answers else None
            answers.append(before if isinstance(before, Unavailable) else self._find(area))
        return answers

    def _find(self, area: Area) -> Answer[Border]:
        target = "postcode" if area.kind is AreaKind.POSTCODE else "kommune"
        # The register writes municipality codes with four digits.
        question = {"input": area.code.zfill(4), "target": target, "limit": 1, "geometry": True}
        reply = self._service.ask("/search", question)
        if isinstance(reply, Unavailable):
            return reply
        try:
            matches = reply["matches"]
            # A code can also match as a name, so the match must have the code that we asked for.
            if not matches or matches[0]["meta"]["upstream"][target]["id"].zfill(4) != question["input"]:
                return NotFound()
            return Found(_border(matches[0]["geometry"]["geojson"]))
        except UNEXPECTED_FORM:
            return UNREADABLE


def _border(shape: dict[str, Any]) -> Border:
    has_several = {"Polygon": False, "MultiPolygon": True}[shape["type"]]
    polygons = shape["coordinates"] if has_several else [shape["coordinates"]]
    return tuple(_polygon(part) for part in polygons)


def _polygon(rings: list[list[list[float]]]) -> Polygon:
    return tuple(tuple(to_degrees(point[0], point[1], _DIGITS) for point in ring) for ring in rings)
