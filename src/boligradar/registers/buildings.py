"""The buildings of a home, from the building register (BBR), through Datafordeler.

The owner reports these facts, so they can be old or wrong.
Codes: https://teknik.bbr.dk/kodelister, read on 28 December 2026.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from functools import partial
from typing import Any

from boligradar.model import Building, BuildingKind, Buildings, Heating, Roof, Site, Unit
from boligradar.registers.base import Answer
from boligradar.registers.cadastre import find_property
from boligradar.registers.datafordeler import Datafordeler
from boligradar.registers.dwelling import IN_USE, find_dwelling

_UNIT = (
    "id_lokalId bygning enh027ArealTilBeboelse enh031AntalVaerelser enh065AntalVandskylledeToiletter "
    "enh066AntalBadevaerelser enh051Varmeinstallation enh052Opvarmningsmiddel"
)
_BUILDING = (
    "id_lokalId status grund byg021BygningensAnvendelse byg026Opfoerelsesaar byg027OmTilbygningsaar "
    "byg032YdervaeggensMateriale byg033Tagdaekningsmateriale byg035SupplerendeTagdaekningsMateriale "
    "byg036AsbestholdigtMateriale byg038SamletBygningsareal byg039BygningensSamledeBoligAreal "
    "byg041BebyggetAreal byg042ArealIndbyggetGarage byg043ArealIndbyggetCarport byg054AntalEtager "
    "byg056Varmeinstallation byg057Opvarmningsmiddel byg058SupplerendeVarme"
)
_FLOOR = (
    "status eta020SamletArealAfEtage eta021ArealAfUdnyttetDelAfTagetage eta023ArealAfLovligBeboelseIKaelder "
    "eta025Etagetype"
)
_BASEMENT = "2"  # Etagetype
_ON_UNITS = "99"  # the heating is registered on each dwelling

_KINDS = {
    "910": BuildingKind.GARAGE,
    "920": BuildingKind.CARPORT,
    "930": BuildingKind.OUTBUILDING,
    "940": BuildingKind.GREENHOUSE,
    "950": BuildingKind.OPEN_ROOF,
    "960": BuildingKind.GARDEN_ROOM,
}
_HEATING = {
    "1": Heating.DISTRICT,
    "3": Heating.SOLID,  # a stove for solid and liquid fuel
    "5": Heating.HEAT_PUMP,
    "7": Heating.ELECTRIC,
    "8": Heating.GAS,
    "9": Heating.NONE,
}
_CENTRAL = {"2", "6"}  # central heating with one burner or two. The fuel tells the kind.
_FUEL = {
    "1": Heating.ELECTRIC,
    "2": Heating.GAS,
    "3": Heating.OIL,
    "4": Heating.SOLID,
    "6": Heating.SOLID,
    "7": Heating.GAS,
}
_EXTRA_HEATING = {
    "1": "Heat pump",
    "2": "Wood stove or similar, with a chimney",
    "3": "Fireplace without a chimney",
    "4": "Solar heating",
    "5": "Open fireplace",
    "6": "Gas heater",
    "7": "Electric heating",
    "10": "Biogas",
    "80": "Other",
}
_ROOFS = {
    "1": Roof.FELT,
    "2": Roof.FELT,
    "3": Roof.FIBRE_CEMENT,
    "4": Roof.CONCRETE,
    "5": Roof.CLAY,
    "6": Roof.METAL,
    "7": Roof.THATCH,
    "10": Roof.SAFE_FIBRE_CEMENT,
    "11": Roof.PLASTIC,
    "12": Roof.GLASS,
    "20": Roof.GREEN,
    "90": Roof.OTHER,
}
_WALLS = {
    "1": "Brick",
    "2": "Lightweight concrete blocks",
    "3": "Fibre cement, can contain asbestos",
    "4": "Half-timbered",
    "5": "Wood",
    "6": "Concrete elements",
    "8": "Metal",
    "10": "Fibre cement without asbestos",
    "11": "Plastic",
    "12": "Glass",
    "90": "Another material",
}
_ASBESTOS_IN_ROOF = {"2", "3"}


class BuildingRegister:
    name = "BBR"
    credit = "Bygninger: Bygnings- og Boligregistret (BBR), CC BY 4.0"

    def __init__(self, service: Datafordeler) -> None:
        self._service = service

    def lookup(self, questions: Sequence[Site]) -> list[Answer[Buildings]]:
        return [self._service.answer(partial(self._find, site)) for site in questions]

    def _find(self, site: Site) -> Buildings | None:
        """None when the register has no dwelling at the address, or several."""
        unit = find_dwelling(self._service, site, _UNIT).unit
        if unit is None:
            return None
        main_id = unit["bygning"]
        [main] = self._service.find("BBR_Bygning", _BUILDING, id_lokalId=[main_id])
        floors = [
            floor
            for floor in self._service.find("BBR_Etage", _FLOOR, bygning=[main_id])
            if floor["status"] in IN_USE
        ]
        land = find_property(self._service, site)
        # The land of condominiums has the buildings of all of them.
        has_own_land = land is not None and land.has_own_land
        others = self._service.find("BBR_Bygning", _BUILDING, grund=[main["grund"]]) if has_own_land else []
        return Buildings(
            unit=Unit(
                living_area=_number(unit["enh027ArealTilBeboelse"]),
                rooms=unit["enh031AntalVaerelser"],
                bathrooms=unit["enh066AntalBadevaerelser"],
                toilets=unit["enh065AntalVandskylledeToiletter"],
            ),
            main=_building(main, unit),
            basement=_total(floors, "eta020SamletArealAfEtage", _BASEMENT),
            basement_to_live_in=_total(floors, "eta023ArealAfLovligBeboelseIKaelder", _BASEMENT),
            used_attic=_total(floors, "eta021ArealAfUdnyttetDelAfTagetage"),
            others=tuple(
                _building(one) for one in others if one["status"] in IN_USE and one["id_lokalId"] != main_id
            ),
        )


def _building(entry: dict[str, Any], unit: dict[str, Any] | None = None) -> Building:
    built, rebuilt = _year(entry["byg026Opfoerelsesaar"]), _year(entry["byg027OmTilbygningsaar"])
    use = str(entry["byg021BygningensAnvendelse"])
    roof = _ROOFS.get(entry["byg033Tagdaekningsmateriale"])
    roofs = {roof, _ROOFS.get(entry["byg035SupplerendeTagdaekningsMateriale"])}
    heating = entry["byg056Varmeinstallation"], entry["byg057Opvarmningsmiddel"]
    if heating[0] == _ON_UNITS and unit:
        heating = unit["enh051Varmeinstallation"], unit["enh052Opvarmningsmiddel"]
    return Building(
        kind=_KINDS.get(use, BuildingKind.HOME if use.startswith("1") else BuildingKind.OTHER),
        build_year=built,
        # A year before the build year is a mistake, and the same year is no rebuilding.
        rebuilt_year=rebuilt if rebuilt and (not built or rebuilt > built) else None,
        area=_number(entry["byg038SamletBygningsareal"]),
        living_area=_number(entry["byg039BygningensSamledeBoligAreal"]),
        footprint=_number(entry["byg041BebyggetAreal"]),
        garage=_number(entry["byg042ArealIndbyggetGarage"]),
        carport=_number(entry["byg043ArealIndbyggetCarport"]),
        floors=entry["byg054AntalEtager"] or None,
        walls=_WALLS.get(entry["byg032YdervaeggensMateriale"]),
        roof=roof,
        can_have_asbestos_roof=Roof.FIBRE_CEMENT in roofs
        or entry["byg036AsbestholdigtMateriale"] in _ASBESTOS_IN_ROOF,
        heating=_heating(*heating),
        extra_heating=_EXTRA_HEATING.get(entry["byg058SupplerendeVarme"]),
    )


def _year(value: int | None) -> int | None:
    """The register writes the year 1000 when nobody knows it."""
    return value if value and value > 1000 else None


def _heating(installation: str | None, fuel: str | None) -> Heating | None:
    if installation in _CENTRAL:
        return _FUEL.get(fuel or "", Heating.OTHER)
    return _HEATING.get(installation or "")


def _number(value: float | None) -> Decimal | None:
    """The register writes nothing for a missing part, and sometimes zero."""
    return Decimal(str(value)) if value else None


def _total(floors: Sequence[dict[str, Any]], column: str, kind: str | None = None) -> Decimal:
    areas = [floor[column] or 0 for floor in floors if kind is None or floor["eta025Etagetype"] == kind]
    return Decimal(sum(areas))
