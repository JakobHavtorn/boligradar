"""Types that all modules share. This module imports nothing else from Boligradar."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer


def plain_number(value: Decimal) -> int | float:
    """A number for JSON. Whole numbers stay whole."""
    return int(value) if value == value.to_integral_value() else float(value)


Number = Annotated[
    Decimal,
    Field(allow_inf_nan=False),
    PlainSerializer(plain_number, return_type=int | float, when_used="json"),
]


class IfUnknown(StrEnum):
    FLAG = "flag"  # keep the home, and say what is unknown
    KEEP = "keep"
    EXCLUDE = "exclude"


class HomeType(StrEnum):
    HOUSE = "house"
    TERRACED_HOUSE = "terraced_house"


class Status(StrEnum):
    FOR_SALE = "for_sale"
    SOLD = "sold"  # the source says "sold"
    GONE = "gone"  # The listing disappeared. This is not the same as sold.


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class AreaKind(StrEnum):
    POSTCODE = "postcode"
    MUNICIPALITY = "municipality"


class Area(Frozen):
    """The smallest piece of the country that a source can search: one postcode or one municipality."""

    kind: AreaKind
    code: str  # the postcode, or the official municipality code

    def __str__(self) -> str:
        return f"{self.kind}:{self.code}"

    @classmethod
    def parse(cls, text: str) -> Self:
        kind, _, code = text.partition(":")
        return cls(kind=AreaKind(kind), code=code)


class Address(Frozen):
    street: str  # street name with number, floor and door, as the source writes it
    postcode: str
    city: str


class ParkingKind(StrEnum):
    GARAGE = "garage"
    CARPORT = "carport"


class CoveredParking(Frozen):
    """One garage or carport. A home can have several."""

    kind: ParkingKind
    area: Decimal | None = None


class ListingFields(Frozen):
    """What a source states about a home. None means "not stated", which is different from "no"."""

    price: Decimal | None = None
    owner_cost: Decimal | None = None  # Ejerudgift per month: property taxes, insurance and fixed fees.
    living_area: Decimal | None = None
    plot_size: Decimal | None = None
    rooms: int | None = None
    bathrooms: int | None = None
    toilets: int | None = None
    floors: int | None = None
    build_year: int | None = None
    energy_label: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    posted: date | None = None
    covered_parking: tuple[CoveredParking, ...] | None = None  # None when the source mentions none

    def completed_by(self, other: ListingFields) -> ListingFields:
        """These fields, with the values of `other` where this one states nothing."""
        stated = {
            name: value for name in type(self).model_fields if (value := getattr(self, name)) is not None
        }
        return other.model_copy(update=stated)

    def parking_area(self, kind: ParkingKind) -> Decimal | None:
        """The total area of the garages or the carports. None when we know of none, or not every area."""
        areas = [one.area for one in self.covered_parking or () if one.kind is kind]
        known = [area for area in areas if area is not None]
        return sum(known, Decimal(0)) if areas and len(known) == len(areas) else None


class ListingRef(Frozen):
    """A home in a source's result list, with the basic fields that the list shows."""

    source: str
    external_id: str
    url: str
    own: bool  # Whether the source sells the home itself. Only then does it have a page with details.
    agent: str | None = None  # the selling agent, when the source tells
    address: Address
    home_type: HomeType
    status: Status = Status.FOR_SALE
    fields: ListingFields = ListingFields()


class UnreadableEntry(Frozen):
    """A home in a source's result list that we could not read."""

    external_id: str | None  # None when we cannot tell which home it is
    reason: str


class Problem(Frozen):
    """A part of a page that looks changed, so we could not read its facts."""

    part: str
    facts: tuple[str, ...]  # the names of the listing fields that the part gives, or "text"


class ListingDetails(Frozen):
    """What a source's own page about a home adds."""

    fields: ListingFields
    text: str | None = None
    problems: tuple[Problem, ...] = ()

    @property
    def unreadable(self) -> frozenset[str]:
        """The facts that the page may state, in parts that we could not read."""
        return frozenset(fact for problem in self.problems for fact in problem.facts)


class Home(Frozen):
    """One dwelling, with the values that its listings give."""

    id: int
    address: Address
    home_type: HomeType
    status: Status
    areas: frozenset[Area]  # the areas whose searches showed this home
    fields: ListingFields
    source: str
    url: str
    own: bool
    agent: str | None
    text: str | None
    # Whether we have read the listing's own page since its entry in the result list last changed.
    is_read: bool
    unreadable: frozenset[str] = frozenset()  # the facts in changed parts of that page
    first_seen: datetime
    updated: datetime  # when a stored value last changed


class LoanType(StrEnum):
    """The Danish mortgage types that a search can choose."""

    FIXED = "fixed"
    F5 = "f5"
    F3 = "f3"
    F1 = "f1"


Percent = Annotated[Number, Field(ge=0, le=100)]
Amount = Annotated[Number, Field(ge=0)]


class LoanChoice(Frozen):
    """What a search changes in the loan. None means the value from the settings."""

    type: LoanType | None = None
    term_years: Annotated[int, Field(ge=1, le=40)] | None = None
    interest_rate: Annotated[Number, Field(ge=0, le=20)] | None = None  # percent per year
    interest_rate_entered: date | None = None
    tax_rate: Percent | None = None  # the tax value of interest, in percent


class Budget(Frozen):
    """What the household can pay. A price limit is an ordinary limit, so it is not here."""

    cash: Amount | None = None  # What the household puts in. None counts as nothing.
    max_loan: Amount | None = None
    max_monthly_cost: Amount | None = None
    if_unknown: IfUnknown = IfUnknown.FLAG
    loan: LoanChoice = LoanChoice()
