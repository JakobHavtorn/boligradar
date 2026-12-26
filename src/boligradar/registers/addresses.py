"""The official address register, through Bifrost on Dataforsyningen.

Documentation: https://docs.dataforsyningen.dk/bifrost
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from itertools import batched
from typing import Any

import httpx2
from pyproj import Transformer

from boligradar.model import Address, RegisteredAddress
from boligradar.registers.base import Answer, Found, NotFound, Unavailable
from boligradar.registers.street_address import StreetAddress

SITE = "https://bifrost.dataforsyningen.dk"
USER_AGENT = "boligradar (+https://github.com/JakobHavtorn/boligradar)"
_MOST_PER_REQUEST = 1000
_TRIES = 3
_LONGEST_PAUSE = 10.0
_HELP = 'README.md explains how to get one, under "Addresses".'
# The register gives EPSG:25832, in metres. The map needs longitude and latitude.
_TO_WGS84 = Transformer.from_crs(25832, 4326, always_xy=True)
# What Python raises when a value has another form than we expect.
_UNEXPECTED_FORM = (AttributeError, LookupError, TypeError, ValueError)


class AddressRegister:
    name = "Danmarks Adresseregister"
    credit = "Adressedata: Klimadatastyrelsen, CC BY 4.0"

    def __init__(
        self,
        read_key: Callable[[], str | None],
        transport: httpx2.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """`read_key` runs before each lookup, so a new key works without a restart."""
        self._read_key = read_key
        self._transport = transport
        self._sleep = sleep

    def lookup(self, questions: Sequence[Address]) -> list[Answer[RegisteredAddress]]:
        parsed = [StreetAddress.parse(one.street, one.postcode) for one in questions]
        askable = list(dict.fromkeys(one for one in parsed if one))
        answers: dict[StreetAddress, Answer[RegisteredAddress]] = {}
        for batch in batched(askable, _MOST_PER_REQUEST, strict=False):
            answers |= zip(batch, self._ask(batch), strict=True)
        return [answers[one] if one else NotFound() for one in parsed]

    def _ask(self, batch: Sequence[StreetAddress]) -> list[Answer[RegisteredAddress]]:
        reply = self._send([{"components": _components(one), "limit": 1} for one in batch])
        if isinstance(reply, Unavailable):
            return [reply] * len(batch)
        try:
            entries = reply.json()
            if len(entries) != len(batch):
                raise ValueError("another number of answers than questions")
            return [_answer(one, entry) for one, entry in zip(batch, entries, strict=True)]
        except _UNEXPECTED_FORM:
            return [Unavailable("The address service gave an answer that we cannot read.")] * len(batch)

    def _send(self, body: object) -> httpx2.Response | Unavailable:
        key = self._read_key()
        if not key:
            return Unavailable(f"Addresses are not looked up, because there is no key. {_HELP}")
        headers = {"Authorization": f"Bearer {key}", "User-Agent": USER_AGENT}
        with httpx2.Client(headers=headers, timeout=40, transport=self._transport) as http:
            for left in reversed(range(_TRIES)):
                try:
                    reply = http.post(f"{SITE}/resolve", json=body)
                except httpx2.HTTPError as error:
                    # Only the kind of error, because its text could repeat what we sent.
                    return Unavailable(f"The address service did not answer ({type(error).__name__}).")
                if reply.status_code != 503 or left == 0:
                    break
                self._sleep(_pause(reply))
        if reply.status_code == 401:
            return Unavailable(
                "The address service refused the key. It may have expired: a key on a personal account lasts "
                f"14 days, and you can renew it. {_HELP}"
            )
        if reply.status_code != 200:
            return Unavailable(f"The address service answered {reply.status_code}.")
        return reply


def _pause(reply: httpx2.Response) -> float:
    asked = reply.headers.get("Retry-After", "")
    return min(float(asked), _LONGEST_PAUSE) if asked.isdecimal() else 1.0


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
    longitude, latitude = _TO_WGS84.transform(easting, northing, errcheck=True)
    return Found(
        RegisteredAddress(
            register_id=match["meta"]["upstream"][kind]["id"],
            municipality=parts["kommuner"][0]["kommunekode"].lstrip("0"),
            latitude=round(latitude, 6),
            longitude=round(longitude, 6),
        )
    )
