"""The property and the land of a home, from the cadastre (Matriklen), through Datafordeler."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from functools import partial
from typing import Any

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
        return [self._service.answer(partial(self._find, site)) for site in questions]

    def _find(self, site: Site) -> Property | None:
        find = self._service.find
        home = find_dwelling(self._service, site, "id_lokalId bygning")
        [house_number] = find("DAR_Husnummer", "jordstykke", id_lokalId=[home.house_number])
        here = _valid_first(
            find(
                "MAT_Jordstykke",
                "samletFastEjendomLokalId status",
                id_lokalId=filter(None, [house_number["jordstykke"]]),
            )
        )
        if not here:
            return None
        land = here[0]["samletFastEjendomLokalId"]
        whole = _valid_first(
            find(
                "MAT_SamletFastEjendom", "BFEnummer hovedejendomOpdeltIEjerlejligh status", id_lokalId=[land]
            )
        )[0]
        parcels = [
            one
            for one in find(
                "MAT_Jordstykke",
                "matrikelnummer ejerlavLokalId registreretAreal status",
                samletFastEjendomLokalId=[land],
            )
            if one["status"] == _VALID
        ]
        districts = {
            one["id_lokalId"]: one["ejerlavsnavn"]
            for one in find(
                "MAT_Ejerlav",
                "id_lokalId ejerlavsnavn",
                id_lokalId=[one["ejerlavLokalId"] for one in parcels],
            )
        }
        has_condominiums = bool(whole["hovedejendomOpdeltIEjerlejligh"])
        own_number = self._number_of_part(home.unit) if home.unit else None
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

    def _number_of_part(self, unit: dict[str, str]) -> int | None:
        """The number of a property without land: a condominium, or a building on the land of another."""
        find = self._service.find
        condominiums = find("BBR_EnhedEjendomsrelation", "ejerlejlighed", enhed=[unit["id_lokalId"]])
        parts = [one["ejerlejlighed"] for one in condominiums]
        if not any(parts):
            buildings = find(
                "BBR_BygningEjendomsrelation", "bygningPaaFremmedGrund", bygning=[unit["bygning"]]
            )
            parts = [one["bygningPaaFremmedGrund"] for one in buildings]
        numbers = {
            one["bfeNummer"]
            for one in find("BBR_Ejendomsrelation", "bfeNummer", id_lokalId=filter(None, parts))
        }
        return int(numbers.pop()) if len(numbers) == 1 else None
