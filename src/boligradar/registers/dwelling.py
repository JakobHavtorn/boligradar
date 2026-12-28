"""Finds the dwelling of a home in the building register (BBR), which all facts about it depend on."""

from __future__ import annotations

from typing import Any, NamedTuple

from boligradar.model import Site
from boligradar.registers.datafordeler import Datafordeler

IN_USE = ("6", "7")  # "Opført" and "Gældende". Other codes are plans, history and mistakes.
_ADDRESS_IN_USE = ("2", "3")


class Dwelling(NamedTuple):
    house_number: str  # the ID of the house number
    unit: dict[str, Any] | None  # None when the building register has none, or when we cannot tell which


def find_dwelling(service: Datafordeler, site: Site, fields: str) -> Dwelling:
    """`fields` names the columns of the unit. Raises `NoAnswer`."""
    if site.is_house_number:
        house_number = site.register_id
        addresses = [
            one["id_lokalId"]
            for one in service.find("DAR_Adresse", "id_lokalId status", husnummer=[house_number])
            if one["status"] in _ADDRESS_IN_USE
        ]
    else:
        [address] = service.find("DAR_Adresse", "husnummer", id_lokalId=[site.register_id])
        house_number, addresses = address["husnummer"], [site.register_id]
    units = [
        one
        for one in service.find("BBR_Enhed", f"status {fields}", adresseIdentificerer=addresses)
        if one["status"] in IN_USE
    ]
    return Dwelling(house_number, units[0] if len(units) == 1 else None)
