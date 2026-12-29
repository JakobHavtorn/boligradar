"""The postcodes that a shape touches (DAGI), through Datafordeler."""

from __future__ import annotations

from collections.abc import Sequence

from boligradar.model import Polygon
from boligradar.registers.base import Answer
from boligradar.registers.coordinates import to_metres
from boligradar.registers.datafordeler import Datafordeler
from boligradar.registers.shapes import polygon_text


class PostcodeRegister:
    name = "Danmarks Administrative Geografiske Inddeling"
    credit = "Grænser: Klimadatastyrelsen, CC BY 4.0"

    def __init__(self, service: Datafordeler) -> None:
        self._service = service

    @property
    def problem(self) -> str | None:
        """Why no question can be asked now."""
        return self._service.key_problem

    def lookup(self, questions: Sequence[Polygon]) -> list[Answer[tuple[str, ...]]]:
        return [self._find(shape) for shape in questions]

    def _find(self, shape: Polygon) -> Answer[tuple[str, ...]]:
        text = polygon_text([to_metres(*point) for point in ring] for ring in shape)

        def read() -> tuple[str, ...] | None:
            found = self._service.touching("DAGI_Postnummerinddeling", "postnummer", text)
            return tuple(sorted({one["postnummer"] for one in found})) or None

        return self._service.answer(read)
