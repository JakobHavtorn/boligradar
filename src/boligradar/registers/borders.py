"""The official borders of postcodes and municipalities (DAGI), through Datafordeler.

We simplify them, so they serve for a map only. Never use them to decide whether a home is inside.
"""

from __future__ import annotations

from collections.abc import Sequence

from boligradar.model import Area, AreaKind, Border
from boligradar.registers.base import Answer, Unavailable
from boligradar.registers.coordinates import to_degrees
from boligradar.registers.datafordeler import Datafordeler
from boligradar.registers.shapes import polygons_of, simplified

_TOLERANCE = 15.0  # metres. The border of a municipality has over ten thousand points without this.
_DIGITS = 5  # about one metre


class BorderRegister:
    name = "Danmarks Administrative Geografiske Inddeling"
    credit = "Grænser: Klimadatastyrelsen, CC BY 4.0"

    def __init__(self, service: Datafordeler) -> None:
        self._service = service

    def lookup(self, questions: Sequence[Area]) -> list[Answer[Border]]:
        """One request for each border, because it can be large. After a fault, the rest is not asked."""
        answers: list[Answer[Border]] = []
        for area in questions:
            before = answers[-1] if answers else None
            answers.append(before if isinstance(before, Unavailable) else self._find(area))
        return answers

    def _find(self, area: Area) -> Answer[Border]:
        def read() -> Border | None:
            if area.kind is AreaKind.POSTCODE:
                found = self._service.find(
                    "DAGI_Postnummerinddeling", "geometri {wkt}", postnummer=[area.code]
                )
            else:
                # The register writes municipality codes with four digits.
                code = area.code.zfill(4)
                found = self._service.find("DAGI_Kommuneinddeling", "geometri {wkt}", kommunekode=[code])
            return _border([one["geometri"]["wkt"] for one in found]) or None

        return self._service.answer(read)


def _border(shapes: Sequence[str]) -> Border:
    polygons = []
    for rings in (rings for shape in shapes for rings in polygons_of(shape)):
        outer, *holes = [simplified(ring, _TOLERANCE) for ring in rings]
        if outer:
            kept = [outer, *filter(None, holes)]
            polygons.append(tuple(tuple(to_degrees(*point, _DIGITS) for point in ring) for ring in kept))
    return tuple(polygons)
