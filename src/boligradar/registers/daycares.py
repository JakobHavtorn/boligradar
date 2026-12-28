"""Where the buildings for daycare are, in the building register (BBR).

The register gives no names. But volunteers have put only about half of all daycares on their map.
"""

from __future__ import annotations

from boligradar.model import Point
from boligradar.registers.base import Found
from boligradar.registers.coordinates import to_degrees
from boligradar.registers.datafordeler import Datafordeler
from boligradar.registers.dwelling import IN_USE
from boligradar.registers.shapes import point_of

CREDIT = "Bygninger til daginstitutioner: Bygnings- og Boligregistret, CC BY 4.0"
_DAYCARE = "441"  # "Daginstitution"


def daycare_buildings(service: Datafordeler) -> list[Point] | None:
    """The buildings in the whole country. None when the register does not answer, such as without a key."""
    answer = service.answer(lambda: _read(service))
    return answer.value if isinstance(answer, Found) else None


def _read(service: Datafordeler) -> list[Point]:
    rows = service.find("BBR_Bygning", "status byg404Koordinat {wkt}", byg021BygningensAnvendelse=[_DAYCARE])
    return [
        to_degrees(*point_of(row["byg404Koordinat"]["wkt"]))
        for row in rows
        if row["status"] in IN_USE and row["byg404Koordinat"]
    ]
