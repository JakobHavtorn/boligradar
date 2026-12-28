"""Whether water can reach a home: hollows that fill with rain, and areas that the municipality has marked."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from boligradar.model import Hollow, Site, Water, WaterThreat
from boligradar.registers.base import UNEXPECTED_FORM, Answer, Found, Unavailable
from boligradar.registers.map_service import Layer, MapService
from boligradar.registers.plans import PLANDATA

MILJOEGIS = "https://wfs2-miljoegis.mim.dk/klima/ows"

_HOLLOWS = Layer("klima:lavningermedattributter", "wkb_geometry", ("maxdybde_m", "opfyld_mm", "areal_m2"))
# The high sea levels of MiljøGIS (`klima:hojvandshaendelse...`) are lines along the water, not areas. No home
# is ever inside one, so they would always say "no risk". The areas of the municipal plans are real areas.
_MARKED = Layer("pdk:theme_pdk_oversvoemerosion_vedtaget", "geometri", ("omraadekode",))
_THREATS = {1165001: WaterThreat.FLOOD, 1165002: WaterThreat.EROSION}
# The point of an address is at the door, and the hollow can start at the wall.
_BESIDE = 5


class WaterRegister:
    name = "MiljøGIS og Plandata.dk"
    credit = "Vand: MiljøGIS, Miljøstyrelsen, og kommuneplaner fra Plandata.dk, CC BY 4.0"

    def __init__(self, hollows: MapService | None = None, plans: MapService | None = None) -> None:
        self._hollows = hollows or MapService("MiljøGIS", MILJOEGIS)
        self._plans = plans or MapService("Plandata.dk", PLANDATA)
        self._marks: dict[str, bool] = {}  # whether each municipality has marked any area

    def lookup(self, questions: Sequence[Site]) -> list[Answer[Water]]:
        self._marks.clear()  # A municipality can adopt a new plan while the program runs.
        return [self._find(site) for site in questions]

    def _find(self, site: Site) -> Answer[Water]:
        hollows = self._hollows.around(_HOLLOWS, site.point, _BESIDE)
        if isinstance(hollows, Unavailable):
            return hollows
        marked = self._plans.around(_MARKED, site.point)
        if isinstance(marked, Unavailable):
            return marked
        has_marks = bool(marked) or self._has_marks(site.municipality)
        if isinstance(has_marks, Unavailable):
            return has_marks
        try:
            found = [
                Hollow(
                    depth=Decimal(str(one["maxdybde_m"])),
                    rain=Decimal(str(one["opfyld_mm"])),
                    area=Decimal(str(one["areal_m2"])),
                )
                for one in hollows
            ]
            return Found(
                Water(
                    hollow=min(found, key=lambda one: one.rain, default=None),
                    threats=tuple(sorted({_THREATS[one["omraadekode"]] for one in marked})),
                    municipality_has_marks=has_marks,
                )
            )
        except UNEXPECTED_FORM:
            return self._hollows.unreadable

    def _has_marks(self, municipality: str) -> bool | Unavailable:
        if municipality not in self._marks:
            answer = self._plans.has_any(_MARKED, "komnr", int(municipality))
            if isinstance(answer, Unavailable):
                return answer
            self._marks[municipality] = answer
        return self._marks[municipality]
