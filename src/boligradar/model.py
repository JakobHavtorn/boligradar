"""Types that all modules share. This module imports nothing else from Boligradar."""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class HomeType(StrEnum):
    HOUSE = "house"
    TERRACED_HOUSE = "terraced_house"


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Address(Frozen):
    street: str
    """Street name with number, floor and door, as the source writes it."""
    postcode: str
    city: str


class ListingFields(Frozen):
    """What a source states about a home. None means "not stated", which is different from "no"."""

    price: Decimal | None = None
    living_area: Decimal | None = None
    rooms: int | None = None


class Listing(Frozen):
    """One source's record about a home."""

    source: str
    external_id: str
    url: str
    address: Address
    home_type: HomeType
    fields: ListingFields = ListingFields()


class Home(Frozen):
    """One dwelling, with the values that its listings give."""

    id: int
    address: Address
    home_type: HomeType
    fields: ListingFields
