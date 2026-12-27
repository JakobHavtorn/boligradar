"""The field registry: every value of a home that limits, wishes, sorting and the page can use.

To add a field, add an entry to `FIELDS`. Nothing else needs to change.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum

from boligradar.model import Home, ListingFields, ParkingKind

type Value = Decimal | str | bool
type Stated = Callable[[ListingFields], Value | None]


class Kind(StrEnum):
    NUMBER = "number"
    CATEGORY = "category"
    YES_NO = "yes_no"


class Group(StrEnum):
    HOME = "home"
    COSTS = "costs"
    LOCATION = "location"
    CONDITION = "condition"


@dataclass(frozen=True)
class Subject:
    """A home as a search sees it: its stored values, and the values that other modules calculated for it."""

    home: Home
    today: date
    calculated: Mapping[str, Value | None] = field(default_factory=dict)
    # For an unknown number: what it is at least, from the parts that we do know.
    at_least: Mapping[str, Decimal] = field(default_factory=dict)


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    kind: Kind
    group: Group
    read: Callable[[Subject], Value | None]  # The value for one home. None means that it is unknown.
    unit: str = ""
    step: Decimal = Decimal(1)
    # The least range that a chart of a number shows, also when we have no homes yet.
    typical: tuple[int, int] = (0, 1)
    is_estimate: bool = False
    options: tuple[str, ...] = ()  # the values of a category, in order
    # Reads the value from what a listing states. None for a value that we calculate or the household gives.
    stated: Stated | None = None
    facts: tuple[str, ...] = ()  # the names of the listing fields that `read` uses directly
    needs: tuple[str, ...] = ()  # For a calculated value: the keys of the fields without which it is unknown.


def _stored(name: str) -> Stated:
    def read(fields: ListingFields) -> Value | None:
        value = getattr(fields, name)
        return Decimal(value) if isinstance(value, int) else value

    return read


def _parking(kind: ParkingKind) -> Stated:
    return lambda fields: fields.parking_area(kind)


def _from_listing(stated: Stated) -> Callable[[Subject], Value | None]:
    return lambda subject: stated(subject.home.fields)


def _calculated(name: str) -> Callable[[Subject], Value | None]:
    return lambda subject: subject.calculated.get(name)


def _price_per_m2(subject: Subject) -> Decimal | None:
    fields = subject.home.fields
    if fields.price is None or fields.living_area is None:
        return None
    return (fields.price / fields.living_area).to_integral_value()


def _days_on_market(subject: Subject) -> Decimal | None:
    posted = subject.home.fields.posted
    return Decimal(max(0, (subject.today - posted).days)) if posted else None


def _number(
    key: str,
    label: str,
    group: Group,
    unit: str,
    typical: tuple[int, int],
    step: int = 1,
    read: Callable[[Subject], Value | None] | None = None,
    is_estimate: bool = False,
    needs: tuple[str, ...] = (),
    stated: Stated | None = None,
    facts: tuple[str, ...] = (),
) -> Field:
    """A number that a listing states, by default under the same key. An estimate is calculated instead."""
    if read is None and is_estimate:
        read = _calculated(key)
    elif read is None:
        stated, facts = stated or _stored(key), facts or (key,)
        read = _from_listing(stated)
    return Field(
        key,
        label,
        Kind.NUMBER,
        group,
        read,
        unit,
        Decimal(step),
        typical,
        is_estimate,
        stated=stated,
        facts=facts,
        needs=needs,
    )


_ENERGY_LABELS = ("A2020", "A2015", "A2010", "A", "B", "C", "D", "E", "F", "G")

FIELDS: dict[str, Field] = {
    entry.key: entry
    for entry in [
        _number("price", "Price", Group.COSTS, "kr.", (0, 8_000_000), 50_000),
        _number(
            "price_per_m2",
            "Price per m²",
            Group.COSTS,
            "kr./m²",
            (0, 60_000),
            500,
            _price_per_m2,
            needs=("price", "living_area"),
        ),
        _number("owner_cost", "Owner cost (ejerudgift)", Group.COSTS, "kr./month", (0, 8_000), 100),
        _number(
            "monthly_cost",
            "Monthly cost without heating",
            Group.COSTS,
            "kr./month",
            (0, 40_000),
            250,
            is_estimate=True,
            needs=("price", "owner_cost", "living_area"),
        ),
        _number(
            "loan", "Loan", Group.COSTS, "kr.", (0, 8_000_000), 50_000, is_estimate=True, needs=("price",)
        ),
        _number(
            "maintenance",
            "Maintenance",
            Group.COSTS,
            "kr./month",
            (0, 4_000),
            50,
            is_estimate=True,
            needs=("living_area",),
        ),
        _number(
            "days_on_market",
            "Days on market",
            Group.COSTS,
            "days",
            (0, 365),
            5,
            _days_on_market,
            facts=("posted",),
        ),
        _number("living_area", "Living area", Group.HOME, "m²", (40, 300), 5),
        _number("plot_size", "Plot", Group.HOME, "m²", (0, 2_000), 50),
        _number("rooms", "Rooms", Group.HOME, "", (1, 10)),
        _number("bathrooms", "Bathrooms", Group.HOME, "", (0, 4)),
        _number("toilets", "Toilets", Group.HOME, "", (0, 4)),
        _number("floors", "Floors", Group.HOME, "", (1, 4)),
        _number("own_rating", "Our own rating", Group.HOME, "of 2", (0, 2), read=_calculated("own_rating")),
        *(
            _number(
                f"{kind}_area",
                label,
                Group.HOME,
                "m²",
                (0, 80),
                5,
                stated=_parking(kind),
                facts=("covered_parking",),
            )
            for kind, label in [(ParkingKind.GARAGE, "Garage"), (ParkingKind.CARPORT, "Carport")]
        ),
        _number("build_year", "Build year", Group.CONDITION, "year", (1850, 2026), 5),
        _number("rebuilt_year", "Rebuilt or extended", Group.CONDITION, "year", (1950, 2026), 5),
        Field(
            "energy_label",
            "Energy label",
            Kind.CATEGORY,
            Group.CONDITION,
            _from_listing(_stored("energy_label")),
            options=_ENERGY_LABELS,
            stated=_stored("energy_label"),
            facts=("energy_label",),
        ),
    ]
}
