"""A source of invented homes, for development and tests. No street, price or home here is real."""

from __future__ import annotations

import random
from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal

from boligradar.model import (
    Address,
    Area,
    AreaKind,
    CoveredParking,
    HomeType,
    ListingDetails,
    ListingFields,
    ListingRef,
    ParkingKind,
)
from boligradar.sources.base import TermsCheck

_TOWNS = {"8000": "Aarhus C", "8700": "Horsens", "5700": "Svendborg", "5600": "Faaborg"}
_CENTRES = {"8000": (56.15, 10.20), "8700": (55.86, 9.85), "5700": (55.06, 10.61), "5600": (55.10, 10.24)}
_STREETS = ["Prøvevej", "Opdigtet Allé", "Eksempelstien", "Fantasivænget", "Modelbakken"]
_AGENTS = ["Opdigtet Bolig", "Eksempelmægleren"]
DEMO_AREAS = [Area(kind=AreaKind.POSTCODE, code=code) for code in _TOWNS]


class InventedSource:
    """The same homes for the same seed. Like a real index, it has details for a part of its homes only."""

    name = "invented"
    terms = TermsCheck(date(2026, 12, 26), "Invented data has no terms.")
    reader_version = 1

    def __init__(self, count: int = 60, seed: int = 1, today: date | None = None) -> None:
        self._homes = dict(_invent(number, seed, today or date.today()) for number in range(1, count + 1))

    def search(self, area: Area, home_types: set[HomeType]) -> Iterator[ListingRef]:
        for ref in self._homes:
            if ref.address.postcode == area.code and ref.home_type in home_types:
                yield ref

    def fetch(self, ref: ListingRef) -> ListingDetails:
        return self._homes[ref]


def _invent(number: int, seed: int, today: date) -> tuple[ListingRef, ListingDetails]:
    chance = random.Random(f"{seed}/{number}")
    postcode = chance.choice(list(_TOWNS))
    home_type = chance.choice([HomeType.HOUSE, HomeType.HOUSE, HomeType.TERRACED_HOUSE])
    area = chance.randrange(70, 230)
    own = chance.random() < 0.6
    street = f"{chance.choice(_STREETS)} {number}"
    ref = ListingRef(
        source=InventedSource.name,
        external_id=str(number),
        url=f"https://example.com/homes/{number}",
        own=own,
        agent=InventedSource.name if own else chance.choice(_AGENTS),
        address=Address(street=street, postcode=postcode, city=_TOWNS[postcode]),
        home_type=home_type,
        fields=ListingFields(
            price=Decimal(chance.randrange(9_000, 32_000, 500) * area // 5_000 * 5_000),
            living_area=Decimal(area),
            plot_size=Decimal(chance.randrange(250, 1400)) if home_type is HomeType.HOUSE else None,
            rooms=None if chance.random() < 0.125 else max(2, area // 28),
            energy_label=chance.choice("ABCDEFG"),
        ),
    )
    latitude, longitude = _CENTRES[postcode]
    details = ListingDetails(
        text=f"{street} is an invented home of {area} m². It has a garden and a shed.",
        fields=ListingFields(
            owner_cost=None if chance.random() < 0.1 else Decimal(chance.randrange(1_500, 5_500)),
            bathrooms=chance.choice([1, 1, 2]),
            toilets=chance.choice([1, 2, 2]),
            floors=chance.choice([1, 1, 2]),
            build_year=chance.randrange(1890, 2024),
            covered_parking=_parking(chance),
            latitude=latitude + chance.uniform(-0.04, 0.04),
            longitude=longitude + chance.uniform(-0.06, 0.06),
            posted=today - timedelta(days=chance.randrange(1, 400)),
        ),
    )
    return ref, details


def _parking(chance: random.Random) -> tuple[CoveredParking, ...] | None:
    """Most homes have none, and a few have two garages."""
    garages, carports = chance.choice([0, 0, 0, 0, 0, 0, 1, 1, 2]), chance.choice([0, 0, 1])
    found = [
        CoveredParking(kind=ParkingKind.GARAGE, area=Decimal(chance.randrange(15, 45)))
        for _ in range(garages)
    ] + [
        CoveredParking(kind=ParkingKind.CARPORT, area=Decimal(chance.randrange(12, 36)))
        for _ in range(carports)
    ]
    return tuple(found) or None
