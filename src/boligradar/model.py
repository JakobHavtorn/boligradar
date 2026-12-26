"""Types that all modules share. This module imports nothing else from Boligradar."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict


class HomeType(StrEnum):
    HOUSE = "house"
    TERRACED_HOUSE = "terraced_house"


class Status(StrEnum):
    FOR_SALE = "for_sale"
    SOLD = "sold"
    """The source says "sold"."""
    GONE = "gone"
    """The listing disappeared. This is not the same as sold."""


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class AreaKind(StrEnum):
    POSTCODE = "postcode"
    MUNICIPALITY = "municipality"


class Area(Frozen):
    """The smallest piece of the country that a source can search: one postcode or one municipality."""

    kind: AreaKind
    code: str
    """The postcode, or the official municipality code."""

    def __str__(self) -> str:
        return f"{self.kind}:{self.code}"

    @classmethod
    def parse(cls, text: str) -> Self:
        kind, _, code = text.partition(":")
        return cls(kind=AreaKind(kind), code=code)


class Address(Frozen):
    street: str
    """Street name with number, floor and door, as the source writes it."""
    postcode: str
    city: str


class ListingFields(Frozen):
    """What a source states about a home. None means "not stated", which is different from "no"."""

    price: Decimal | None = None
    owner_cost: Decimal | None = None
    """Ejerudgift per month: property taxes, insurance and fixed fees."""
    living_area: Decimal | None = None
    plot_size: Decimal | None = None
    rooms: int | None = None
    bathrooms: int | None = None
    toilets: int | None = None
    floors: int | None = None
    build_year: int | None = None
    energy_label: str | None = None
    garage_area: Decimal | None = None
    carport_area: Decimal | None = None
    latitude: float | None = None
    longitude: float | None = None
    posted: date | None = None

    def completed_by(self, other: ListingFields) -> ListingFields:
        """These fields, with the values of `other` where this one states nothing."""
        return other.model_copy(update=self.model_dump(exclude_none=True))


class ListingRef(Frozen):
    """A home in a source's result list, with the basic fields that the list shows."""

    source: str
    external_id: str
    url: str
    own: bool
    """Whether the source sells the home itself. Only then does it have a page with details."""
    agent: str | None = None
    """The selling agent, when the source tells."""
    address: Address
    home_type: HomeType
    status: Status = Status.FOR_SALE
    fields: ListingFields = ListingFields()


class ListingDetails(Frozen):
    """What a source's own page about a home adds."""

    fields: ListingFields
    text: str | None = None


class Home(Frozen):
    """One dwelling, with the values that its listings give."""

    id: int
    address: Address
    home_type: HomeType
    status: Status
    areas: frozenset[Area]
    """The areas whose searches showed this home."""
    fields: ListingFields
    source: str
    url: str
    own: bool
    agent: str | None
    text: str | None
    first_seen: datetime
    updated: datetime
    """When a stored value last changed."""
