"""The official address register, through Bifrost on Dataforsyningen."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from itertools import batched
from typing import Any

from boligradar.model import Address, RegisteredAddress
from boligradar.registers.base import UNEXPECTED_FORM, Answer, Found, NotFound, Unavailable
from boligradar.registers.bifrost import UNREADABLE, Bifrost
from boligradar.registers.coordinates import to_degrees
from boligradar.registers.street_address import StreetAddress

_MOST_PER_REQUEST = 1000


class AddressRegister:
    name = "Danmarks Adresseregister"
    credit = "Adressedata: Klimadatastyrelsen, CC BY 4.0"

    def __init__(self, service: Bifrost) -> None:
        self._service = service

    def lookup(self, questions: Sequence[Address]) -> list[Answer[RegisteredAddress]]:
        parsed = [StreetAddress.parse(one.street, one.postcode) for one in questions]
        answers = self._ask_all(one for one in parsed if one)
        # Listings often leave out the door. Then the house number still tells where the home is.
        buildings = {one: one.building for one, answer in answers.items() if answer == NotFound()}
        of_building = self._ask_all(building for one, building in buildings.items() if building != one)
        answers |= {one: of_building[building] for one, building in buildings.items() if building != one}
        return [answers[one] if one else NotFound() for one in parsed]

    def _ask_all(self, questions: Iterable[StreetAddress]) -> dict[StreetAddress, Answer[RegisteredAddress]]:
        answers: dict[StreetAddress, Answer[RegisteredAddress]] = {}
        for batch in batched(dict.fromkeys(questions), _MOST_PER_REQUEST):
            answers |= zip(batch, self._ask(batch), strict=True)
        return answers

    def _ask(self, batch: Sequence[StreetAddress]) -> list[Answer[RegisteredAddress]]:
        reply = self._service.ask("/resolve", [{"components": _components(one), "limit": 1} for one in batch])
        if isinstance(reply, Unavailable):
            return [reply] * len(batch)
        try:
            if len(reply) != len(batch):
                raise ValueError("another number of answers than questions")
            return [_answer(one, entry) for one, entry in zip(batch, reply, strict=True)]
        except UNEXPECTED_FORM:
            return [UNREADABLE] * len(batch)


def _components(address: StreetAddress) -> dict[str, str]:
    parts = {
        "street": address.street,
        "house_number": address.number,
        "house_letter": address.letter,
        "floor": address.floor,
        "door": address.door,
        "postcode": address.postcode,
    }
    return {name: part for name, part in parts.items() if part}


def _answer(asked: StreetAddress, entry: dict[str, Any]) -> Answer[RegisteredAddress]:
    """The service answers with the nearest address that it knows, also for one that does not exist.

    Its score does not show that: a neighbour can score 0.97. So we compare the parts ourselves.
    """
    if entry.get("error"):
        return Unavailable("The address service could not look up every address.")
    if not entry["matches"]:
        return NotFound()
    match = entry["matches"][0]
    parts = match["components"]
    if "house_number" not in parts:
        return NotFound()
    found = [
        StreetAddress(
            street=parts["street"],
            number=parts["house_number"],
            letter=parts.get("house_letter", ""),
            floor=parts.get("floor", ""),
            door=parts.get("door", ""),
            postcode=division["postcode"],
        )
        for division in parts["postcodes"]
    ]
    if not any(asked.is_same_as(one) for one in found):
        return NotFound()
    # A house number and an address inside it have IDs of their own. The question decides which one we need.
    kind = "unit" if asked.floor or asked.door else "entrance"
    easting, northing = match["point"]["coordinates"]
    longitude, latitude = to_degrees(easting, northing)
    return Found(
        RegisteredAddress(
            register_id=match["meta"]["upstream"][kind]["id"],
            municipality=parts["kommuner"][0]["kommunekode"].lstrip("0"),
            latitude=latitude,
            longitude=longitude,
            is_house_number=kind == "entrance",
        )
    )
