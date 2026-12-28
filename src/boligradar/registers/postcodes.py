"""The postcodes that a shape touches, through Bifrost on Dataforsyningen."""

from __future__ import annotations

from collections.abc import Sequence

from boligradar.model import Polygon
from boligradar.registers.base import UNEXPECTED_FORM, Answer, Found, NotFound, Unavailable
from boligradar.registers.bifrost import UNREADABLE, Bifrost
from boligradar.registers.coordinates import to_metres

# The service lists the postcodes inside another area, so we ask for those in each part of the country.
_PARTS_OF_DENMARK = ("1081", "1082", "1083", "1084", "1085")
_MOST = 500  # per part. It has fewer.


class PostcodeRegister:
    name = "Danmarks Administrative Geografiske Inddeling"
    credit = "Grænser: Klimadatastyrelsen, CC BY 4.0"

    def __init__(self, service: Bifrost) -> None:
        self._service = service

    @property
    def problem(self) -> str | None:
        """Why no question can be asked now."""
        return self._service.key_problem

    def lookup(self, questions: Sequence[Polygon]) -> list[Answer[tuple[str, ...]]]:
        return [self._find(shape) for shape in questions]

    def _find(self, shape: Polygon) -> Answer[tuple[str, ...]]:
        rings = [[to_metres(*point) for point in ring] for ring in shape]
        within = {"geojson": {"type": "Polygon", "coordinates": rings}}
        reply = self._service.ask(
            "/project",
            [
                {
                    "input": {"kind": "region", "id": part},
                    "target": "postcode",
                    "limit": _MOST,
                    "within": within,
                }
                for part in _PARTS_OF_DENMARK
            ],
        )
        if isinstance(reply, Unavailable):
            return reply
        try:
            if any(part.get("error") for part in reply):
                return Unavailable("The address service could not look up the drawing.")
            found = {
                match["meta"]["upstream"]["postcode"]["id"] for part in reply for match in part["matches"]
            }
        except UNEXPECTED_FORM:
            return UNREADABLE
        return Found(tuple(sorted(found))) if found else NotFound()
