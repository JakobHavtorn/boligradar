"""Where the buildings for daycare are, in the building register (BBR).

The register gives no names. But volunteers have put only about half of all daycares on their map.
"""

from __future__ import annotations

from pyproj.exceptions import ProjError

from boligradar.model import Point
from boligradar.registers.base import Answer
from boligradar.registers.coordinates import to_degrees
from boligradar.registers.datafordeler import Datafordeler
from boligradar.registers.dwelling import IN_USE
from boligradar.registers.shapes import point_of

CREDIT = "Bygninger til daginstitutioner: Bygnings- og Boligregistret, CC BY 4.0"
_DAYCARE = "441"  # "Daginstitution"


def daycare_buildings(service: Datafordeler) -> Answer[list[Point]]:
    """The buildings in the whole country."""
    return service.answer(lambda: _read(service))


def _read(service: Datafordeler) -> list[Point]:
    rows = service.find("BBR_Bygning", "status byg404Koordinat {wkt}", byg021BygningensAnvendelse=[_DAYCARE])
    texts = [
        row["byg404Koordinat"]["wkt"] for row in rows if row["status"] in IN_USE and row["byg404Koordinat"]
    ]
    points = [point for text in texts if (point := _place(text))]
    if texts and not points:
        raise ValueError("no point in the whole country")
    return points


def _place(text: str) -> Point | None:
    """None for a point that is empty or outside the country. One such row must not lose all others."""
    try:
        return to_degrees(*point_of(text))
    except (ValueError, ProjError):
        return None
