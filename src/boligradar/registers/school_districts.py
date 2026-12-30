"""The public school districts that hold a home, from GeoFA, where the municipalities keep them.

GeoFA ("Geografiske fagdata i GeoDanmark") has all 98 municipalities, and they update it each year. The
service does not read `cql_filter`, so we ask by a box. Terms: CC BY 4.0, with the credit "@geodanmark".
https://www.geodanmark.dk/home/vejledninger/vilkaar-for-data-anvendelse/
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from boligradar.model import SchoolDistrict, SchoolDistricts, Site
from boligradar.registers.base import UNEXPECTED_FORM, Answer, Found, Unavailable
from boligradar.registers.map_service import Layer, MapService

GEOFA = "https://geofa.geodanmark.dk/ows/fkg/fkg"
TERMS = "https://www.geodanmark.dk/home/vejledninger/vilkaar-for-data-anvendelse/"

_DISTRICTS = Layer(
    "fkg:fkg.t_5710_born_skole_dis",
    "geometri",
    ("udd_distrikt_navn", "udd_distrikt_type", "starttrin_kode", "starttrin", "slutttrin", "statuskode"),
)
_SCHOOL = "Skole"  # The layer also has districts of daycares ("Børne") and of crime prevention ("SSP").
_IN_FORCE = 3  # statuskode: "Gældende / Vedtaget"


class SchoolDistrictRegister:
    name = "GeoFA"
    credit = "Skoledistrikter: GeoFA, @geodanmark, CC BY 4.0"

    def __init__(self, service: MapService | None = None) -> None:
        self._service = service or MapService(self.name, GEOFA)

    def lookup(self, questions: Sequence[Site]) -> list[Answer[SchoolDistricts]]:
        return [self._find(site) for site in questions]

    def _find(self, site: Site) -> Answer[SchoolDistricts]:
        found = self._service.containing(_DISTRICTS, site.point)
        if isinstance(found, Unavailable):
            return found
        try:
            districts = {_district(one) for one in found if _is_school_in_force(one)}
        except UNEXPECTED_FORM:
            return self._service.unreadable
        return Found(SchoolDistricts(districts=tuple(sorted(districts, key=lambda one: one.starts_at))))


def _is_school_in_force(entry: dict[str, Any]) -> bool:
    return bool(entry["udd_distrikt_type"] == _SCHOOL and entry["statuskode"] == _IN_FORCE)


def _district(entry: dict[str, Any]) -> SchoolDistrict:
    """Raises KeyError or ValueError when the entry has another form."""
    school = " ".join(str(entry["udd_distrikt_navn"]).split())
    if not school:
        raise ValueError("a district without a name")
    return SchoolDistrict(
        school=school,
        first_grade=entry["starttrin"],
        last_grade=entry["slutttrin"],
        starts_at=int(entry["starttrin_kode"]),
    )
