"""The official address register (DAR), through Datafordeler.

It finds exact texts only. So we get all roads of a postcode, and compare the names ourselves.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from typing import Any

from boligradar.model import Address, RegisteredAddress
from boligradar.registers.base import Answer, Found, NotFound, Unavailable
from boligradar.registers.coordinates import to_degrees
from boligradar.registers.datafordeler import Datafordeler
from boligradar.registers.shapes import point_of
from boligradar.registers.street_address import StreetAddress

# "Gældende" comes first. A new building can have a preliminary address ("foreløbig").
_IN_USE = ("3", "2")

type _House = tuple[str, str, str]  # the road and the postcode, both as their IDs, and the number with letter


class AddressRegister:
    name = "Danmarks Adresseregister"
    credit = "Adressedata: Klimadatastyrelsen, CC BY 4.0"

    def __init__(self, service: Datafordeler) -> None:
        self._service = service

    def lookup(self, questions: Sequence[Address]) -> list[Answer[RegisteredAddress]]:
        parsed = [StreetAddress.parse(one.street, one.postcode) for one in questions]
        asked = list(dict.fromkeys(one for one in parsed if one))
        if not asked:
            return [NotFound()] * len(questions)
        found = self._service.answer(lambda: self._find(asked))
        if isinstance(found, Unavailable):
            return [found if one else NotFound() for one in parsed]
        assert isinstance(found, Found)
        return [
            Found(found.value[one]) if one is not None and one in found.value else NotFound()
            for one in parsed
        ]

    def _find(self, asked: list[StreetAddress]) -> dict[StreetAddress, RegisteredAddress]:
        houses = self._houses(asked)
        units = self._units({one: house for one, house in houses.items() if one.floor or one.door})
        points = {
            one["id_lokalId"]: point_of(one["position"]["wkt"])
            for one in self._service.find(
                "DAR_Adressepunkt",
                "id_lokalId position {wkt}",
                id_lokalId=[house["adgangspunkt"] for house in houses.values()],
            )
        }
        municipalities = {
            one["id_lokalId"]: one["kommunekode"].lstrip("0")
            for one in self._service.find(
                "DAGI_Kommuneinddeling",
                "id_lokalId kommunekode",
                id_lokalId=[house["kommuneinddeling"] for house in houses.values()],
            )
        }
        found = {}
        for one, house in houses.items():
            longitude, latitude = to_degrees(*points[house["adgangspunkt"]])
            # Listings often leave out the door. Then the house number still tells where the home is.
            found[one] = RegisteredAddress(
                register_id=units.get(one, house["id_lokalId"]),
                municipality=municipalities[house["kommuneinddeling"]],
                latitude=latitude,
                longitude=longitude,
                is_house_number=one not in units,
            )
        return found

    def _houses(self, asked: Iterable[StreetAddress]) -> dict[StreetAddress, dict[str, Any]]:
        """The entry of the house number for each address that the register has."""
        postcodes = {
            one["id_lokalId"]: one["postnr"]
            for one in self._service.find(
                "DAR_Postnummer", "id_lokalId postnr", postnr=[one.postcode for one in asked]
            )
        }
        links = self._service.find(
            "DAR_NavngivenVejPostnummer", "navngivenVej postnummer", postnummer=postcodes
        )
        names = {
            road["id_lokalId"]: road["vejnavn"] or ""
            for road in self._service.find(
                "DAR_NavngivenVej", "id_lokalId vejnavn", id_lokalId=[link["navngivenVej"] for link in links]
            )
        }
        roads: dict[tuple[str, str], set[tuple[str, str]]] = defaultdict(set)
        for link in links:
            road, postcode = link["navngivenVej"], link["postnummer"]
            if name := names.get(road):
                roads[postcodes[postcode], StreetAddress.plain(name)].add((road, postcode))
        candidates = {one: roads.get((one.postcode, StreetAddress.plain(one.street)), set()) for one in asked}
        numbers = self._numbers({road for found in candidates.values() for road, _ in found})
        houses = {}
        for one, found in candidates.items():
            matches = [house for place in found if (house := numbers.get((*place, one.number + one.letter)))]
            # Two roads with the same name in one postcode: we cannot tell which one it is.
            if len(matches) == 1:
                houses[one] = matches[0]
        return houses

    def _numbers(self, roads: Iterable[str]) -> dict[_House, dict[str, Any]]:
        entries = _in_use(
            self._service.find(
                "DAR_Husnummer",
                "id_lokalId navngivenVej postnummer husnummertekst status adgangspunkt kommuneinddeling",
                navngivenVej=roads,
            )
        )
        return {
            (one["navngivenVej"], one["postnummer"], one["husnummertekst"].upper()): one for one in entries
        }

    def _units(self, houses: dict[StreetAddress, dict[str, Any]]) -> dict[StreetAddress, str]:
        """The ID of the dwelling for each address with a floor or a door."""
        entries = _in_use(
            self._service.find(
                "DAR_Adresse",
                "id_lokalId husnummer etagebetegnelse doerbetegnelse status",
                husnummer=[house["id_lokalId"] for house in houses.values()],
            )
        )
        units = {
            (one["husnummer"], one["etagebetegnelse"] or "", (one["doerbetegnelse"] or "").lower()): str(
                one["id_lokalId"]
            )
            for one in entries
        }
        return {
            one: unit
            for one, house in houses.items()
            if (unit := units.get((house["id_lokalId"], one.floor, one.door)))
        }


def _in_use(entries: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The addresses that are in use. The best ones come last, so that they win in a dictionary."""
    used = [one for one in entries if one["status"] in _IN_USE]
    return sorted(used, key=lambda one: _IN_USE.index(one["status"]), reverse=True)
