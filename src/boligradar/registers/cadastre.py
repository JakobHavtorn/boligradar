"""The property and the land of a home, from the cadastre (Matriklen), through Datafordeler."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from functools import partial
from typing import Any, NamedTuple

import shapely

from boligradar.model import Parcel, Property, Site
from boligradar.registers.base import Answer
from boligradar.registers.datafordeler import Datafordeler
from boligradar.registers.dwelling import find_dwelling

_VALID = "Gældende"


def _valid_first(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """While a surveyor changes the land, the register has a preliminary entry beside the valid one."""
    return sorted(entries, key=lambda one: one["status"] != _VALID)


class CadastreRegister:
    name = "Matriklen"
    credit = "Ejendom: Matriklen, Klimadatastyrelsen, CC BY 4.0"

    def __init__(self, service: Datafordeler) -> None:
        self._service = service

    def lookup(self, questions: Sequence[Site]) -> list[Answer[Property]]:
        return [self._service.answer(partial(find_property, self._service, site)) for site in questions]


class ParcelKey(NamedTuple):
    """How other registers name a parcel."""

    district: int  # ejerlavskode
    number: str  # matrikelnummer


def find_parcels(service: Datafordeler, site: Site) -> list[ParcelKey]:
    """The parcels of the land of a home, also when others share it. Raises `NoAnswer`."""
    find = service.find
    land = _find_land(service, find_dwelling(service, site, "id_lokalId").house_number)
    parcels = _find_valid_parcels(service, land) if land else []
    codes = {
        one["id_lokalId"]: one["ejerlavskode"]
        for one in find(
            "MAT_Ejerlav", "id_lokalId ejerlavskode", id_lokalId=[one["ejerlavLokalId"] for one in parcels]
        )
    }
    return [ParcelKey(int(codes[one["ejerlavLokalId"]]), one["matrikelnummer"]) for one in parcels]


def find_outline(service: Datafordeler, site: Site) -> shapely.Geometry | None:
    """The land of a home in metres, also when others share it. None without land. Raises `NoAnswer`."""
    land = _find_land(service, find_dwelling(service, site, "id_lokalId").house_number)
    parcels = _find_valid_parcels(service, land) if land else []
    surfaces = service.find(
        "MAT_Lodflade", "status geometri {wkt}", jordstykkeLokalId=[one["id_lokalId"] for one in parcels]
    )
    shapes = [shapely.from_wkt(one["geometri"]["wkt"]) for one in surfaces if one["status"] == _VALID]
    return shapely.union_all(shapely.make_valid(shapes)) if shapes else None


def find_property(service: Datafordeler, site: Site) -> Property | None:
    """None when the address has no land. Raises `NoAnswer`."""
    find = service.find
    home = find_dwelling(service, site, "id_lokalId bygning")
    land = _find_land(service, home.house_number)
    if land is None:
        return None
    whole = _valid_first(
        find("MAT_SamletFastEjendom", "BFEnummer hovedejendomOpdeltIEjerlejligh status", id_lokalId=[land])
    )[0]
    parcels = _find_valid_parcels(service, land)
    districts = {
        one["id_lokalId"]: one["ejerlavsnavn"]
        for one in find(
            "MAT_Ejerlav",
            "id_lokalId ejerlavsnavn",
            id_lokalId=[one["ejerlavLokalId"] for one in parcels],
        )
    }
    has_condominiums = bool(whole["hovedejendomOpdeltIEjerlejligh"])
    own_number = _number_of_part(service, home.unit) if home.unit else None
    has_own_land = own_number is None and not has_condominiums
    return Property(
        number=int(whole["BFEnummer"]) if has_own_land else own_number,
        land_number=int(whole["BFEnummer"]),
        has_own_land=has_own_land,
        parcels=tuple(
            Parcel(
                number=one["matrikelnummer"],
                district=districts[one["ejerlavLokalId"]],
                area=Decimal(one["registreretAreal"]),
            )
            for one in parcels
        ),
    )


def _find_land(service: Datafordeler, house_number: str) -> str | None:
    """The ID of the property whose land the house stands on."""
    [entry] = service.find("DAR_Husnummer", "jordstykke", id_lokalId=[house_number])
    here = _valid_first(
        service.find(
            "MAT_Jordstykke",
            "samletFastEjendomLokalId status",
            id_lokalId=filter(None, [entry["jordstykke"]]),
        )
    )
    return str(here[0]["samletFastEjendomLokalId"]) if here else None


def _find_valid_parcels(service: Datafordeler, land: str) -> list[dict[str, Any]]:
    columns = "id_lokalId matrikelnummer ejerlavLokalId registreretAreal status"
    found = service.find("MAT_Jordstykke", columns, samletFastEjendomLokalId=[land])
    return [one for one in found if one["status"] == _VALID]


def _number_of_part(service: Datafordeler, unit: dict[str, Any]) -> int | None:
    """The number of a property without land: a condominium, or a building on the land of another."""
    find = service.find
    condominiums = find("BBR_EnhedEjendomsrelation", "ejerlejlighed", enhed=[unit["id_lokalId"]])
    parts = [one["ejerlejlighed"] for one in condominiums]
    if not any(parts):
        buildings = find("BBR_BygningEjendomsrelation", "bygningPaaFremmedGrund", bygning=[unit["bygning"]])
        parts = [one["bygningPaaFremmedGrund"] for one in buildings]
    numbers = {
        one["bfeNummer"] for one in find("BBR_Ejendomsrelation", "bfeNummer", id_lokalId=filter(None, parts))
    }
    return int(numbers.pop()) if len(numbers) == 1 else None
