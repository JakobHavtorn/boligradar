"""Invented homes for development. No street, price or home here is real."""

from __future__ import annotations

import random
from decimal import Decimal

from boligradar.model import Address, HomeType, Listing, ListingFields

SOURCE = "invented"
_TOWNS = [("8000", "Aarhus C"), ("8700", "Horsens"), ("5700", "Svendborg"), ("5600", "Faaborg")]
_STREETS = ["Prøvevej", "Opdigtet Allé", "Eksempelstien", "Fantasivænget", "Modelbakken"]


def invented_listings(count: int, seed: int = 1) -> list[Listing]:
    """The same `count` listings for the same seed. About one in eight lacks its room count."""
    chance = random.Random(seed)
    listings = []
    for number in range(1, count + 1):
        postcode, city = chance.choice(_TOWNS)
        area = chance.randrange(70, 230)
        listings.append(
            Listing(
                source=SOURCE,
                external_id=str(number),
                url=f"https://example.com/homes/{number}",
                address=Address(street=f"{chance.choice(_STREETS)} {number}", postcode=postcode, city=city),
                home_type=chance.choice([HomeType.HOUSE, HomeType.HOUSE, HomeType.TERRACED_HOUSE]),
                fields=ListingFields(
                    price=Decimal(chance.randrange(9_000, 32_000, 500) * area // 5_000 * 5_000),
                    living_area=Decimal(area),
                    rooms=None if chance.random() < 0.125 else max(2, area // 28),
                ),
            )
        )
    return listings
