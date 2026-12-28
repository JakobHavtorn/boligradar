"""Listed buildings and preservation values, from the register of the state (FBB)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from boligradar.model import Heritage, Site
from boligradar.registers.base import UNEXPECTED_FORM, Answer, Found, NotFound, Unavailable
from boligradar.registers.map_service import Layer, MapService
from boligradar.registers.street_address import StreetAddress

FBB = "https://www.kulturarv.dk/geoserver/wfs"

# This layer has every building. The one with the name `view_bygning_alle` leaves out the listed ones.
_BUILDINGS = Layer("fbb:view_bygningslag", "pt", ("adresse", "fredet", "bevaringsvaerdi"))
# The register has a point for each building, which can be far from the front door. The address decides.
_SEARCH_WITHIN = 100


class HeritageRegister:
    name = "Fredede og Bevaringsværdige Bygninger"
    credit = "Bevaring: Fredede og Bevaringsværdige Bygninger (FBB), Slots- og Kulturstyrelsen"

    def __init__(self, service: MapService | None = None) -> None:
        self._service = service or MapService(self.name, FBB)

    def lookup(self, questions: Sequence[Site]) -> list[Answer[Heritage]]:
        return [self._find(site) for site in questions]

    def _find(self, site: Site) -> Answer[Heritage]:
        """`NotFound` when the register has no building with this address."""
        around = self._service.around(_BUILDINGS, site.point, _SEARCH_WITHIN)
        if isinstance(around, Unavailable):
            return around
        try:
            buildings = [one for one in around if _is_at(one, site)]
            if not buildings:
                return NotFound()
            # A shed has an entry of its own under the same address. 1 is the highest value.
            values = [one["bevaringsvaerdi"] for one in buildings if one["bevaringsvaerdi"] in range(1, 10)]
            return Found(
                Heritage(
                    is_listed=any(one["fredet"] for one in buildings),
                    preservation_value=min(values, default=None),
                )
            )
        except UNEXPECTED_FORM:
            return self._service.unreadable


def _is_at(building: dict[str, Any], site: Site) -> bool:
    # The register does not state the postcode. All buildings that we asked for are near the home.
    asked = StreetAddress.parse(site.street, site.postcode)
    found = StreetAddress.parse(building["adresse"] or "", site.postcode)
    return asked is not None and found is not None and asked.building.is_same_as(found.building)
