"""The field registry: every value of a home that limits, wishes, sorting and the page can use.

To add a field, add an entry to `FIELDS`. Nothing else needs to change.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum, StrEnum
from typing import Literal, TypeIs

from boligradar.facts import FACTS, FactKind, FactType
from boligradar.model import (
    FIRST_STEP,
    STEP,
    VISITED,
    Buildings,
    Heating,
    Home,
    HomeType,
    ListingFields,
    OpenWaterType,
    ParkingKind,
    PlaceKind,
    Roof,
)
from boligradar.search.market import (
    AREA_WITHIN,
    NEAR_KM,
    NOBODY,
    Basis,
    Market,
    compared_area,
    compared_price,
)

type Value = Decimal | str | bool


class NotApplicable(Enum):
    """The third answer beside a known and an unknown value: the home cannot have one, as with a plot for an
    apartment. It is not missing, so no limit, score or count treats it as unknown."""

    NOT_APPLICABLE = "not applicable"


NOT_APPLICABLE = NotApplicable.NOT_APPLICABLE

type Answer = Value | NotApplicable | None  # None means that the value is unknown.


def is_known(answer: Answer) -> TypeIs[Value]:
    return answer is not None and answer is not NOT_APPLICABLE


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
    # Why a calculated value is unknown, in words for the user, when its field cannot tell.
    reasons: Mapping[str, str] = field(default_factory=dict)
    market: Market = NOBODY  # the homes for sale to compare with, also those that do not fit the search
    has_trips: bool = False  # whether the search has trips to calculate
    # All fields that a search can use now, also those of the household.
    fields: Mapping[str, Field] = field(default_factory=lambda: FIELDS)


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    kind: Kind
    group: Group
    value: Callable[[Subject], Value | None]  # The value for a home that the field applies to.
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
    # When a home of the right type can have a value in this search.
    applies_when: Callable[[Subject], bool] = lambda _: True
    only_for: HomeType | None = None  # The type that alone has the value. The other types do not mention it.
    is_whole: bool = False  # Whether a number is always whole, so that "2 to 3" holds nothing between them.
    compared_with: Basis | None = None  # For a percentage above or below other homes: which ones.
    note: str = ""  # what the user must know to read the value
    # For a value that only a public register gives: the part of `Surroundings` that has it.
    register: Literal["buildings", "noise", "nature", "open_water"] | None = None
    # What the register itself says, for a value that a model can add to.
    in_register: Callable[[Subject], Value | None] | None = None
    # Whether a model can read the value in a text, as the fact with the same key. What a listing or a
    # register states comes before it.
    is_fact: bool = False
    is_in_text: bool = True  # whether a text can state that fact. Otherwise only a photo shows it.
    is_own: bool = False  # whether it is an answer to a question of the household

    def read(self, subject: Subject) -> Answer:
        return self.value(subject) if self.applies_to(subject) else NOT_APPLICABLE

    def applies_to(self, subject: Subject) -> bool:
        """Whether this home can have a value in this search."""
        return self.only_for in (None, subject.home.home_type) and self.applies_when(subject)

    def is_filled_by_estimate(self, subject: Subject) -> bool:
        """Whether we have an estimate for a value that listings state, but none does for this home."""
        if self.is_fact:
            return False
        is_stated = self.stated is None or self.stated(subject.home.fields) is not None
        return not is_stated and is_known(self.read(subject))

    @property
    def is_only_from_model(self) -> bool:
        """Whether no listing and no register can state the value in a field."""
        return self.is_fact and self.stated is None and self.register is None

    def registered(self, subject: Subject) -> Value | None:
        """What the register of this field says."""
        return self.in_register(subject) if self.in_register else self.value(subject)

    def is_from_model(self, subject: Subject) -> bool:
        """Whether the value of this home comes from a model that read a text or looked at photos."""
        fact = subject.home.facts.get(self.key) if self.is_fact else None
        is_stated = self.stated is not None and self.stated(subject.home.fields) is not None
        if fact is None or fact.source is None or is_stated:
            return False
        return self.in_register is None or self.value(subject) != self.registered(subject)


def _stored(name: str) -> Stated:
    def read(fields: ListingFields) -> Value | None:
        value = getattr(fields, name)
        return Decimal(value) if isinstance(value, int) and not isinstance(value, bool) else value

    return read


def _parking(kind: ParkingKind) -> Stated:
    return lambda fields: fields.parking_area(kind)


def _from_listing(stated: Stated) -> Callable[[Subject], Value | None]:
    return lambda subject: stated(subject.home.fields)


def _calculated(name: str) -> Callable[[Subject], Value | None]:
    return lambda subject: subject.calculated.get(name)


def _owner_cost(subject: Subject) -> Value | None:
    """What a listing states, or else our estimate."""
    stated = subject.home.fields.owner_cost
    return subject.calculated.get("owner_cost") if stated is None else stated


def _price_per_m2(subject: Subject) -> Decimal | None:
    price, area = compared_price(subject.home), compared_area(subject.home)
    return (price / area).to_integral_value() if price is not None and area else None


def _days_on_market(subject: Subject) -> Decimal | None:
    posted = subject.home.fields.posted
    return Decimal(max(0, (subject.today - posted).days)) if posted else None


def _beside(basis: Basis, key: str, label: str, note: str) -> Field:
    """How far the price per m² is above other homes, in percent. It is negative below them."""
    return Field(
        key,
        label,
        Kind.NUMBER,
        Group.COSTS,
        lambda subject: subject.market.compare(subject.home, basis).percent,
        "%",
        Decimal(5),
        (-50, 50),
        needs=("price", "technical_price", "living_area"),
        is_whole=True,
        compared_with=basis,
        note=note,
    )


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
    applies_when: Callable[[Subject], bool] = lambda _: True,
    only_for: HomeType | None = None,
    is_whole: bool = False,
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
        applies_when=applies_when,
        only_for=only_for,
        is_whole=is_whole,
    )


def _from_buildings(read: Callable[[Buildings], Value | None]) -> Callable[[Subject], Value | None]:
    """A value of the building register. Unknown until it has found the home."""

    def value(subject: Subject) -> Value | None:
        answer = subject.home.surroundings.buildings
        return read(answer.found) if answer and answer.found else None

    return value


def _of_building(
    key: str, label: str, group: Group, options: Iterable[str], read: Callable[[Buildings], str | None]
) -> Field:
    return Field(
        key,
        label,
        Kind.CATEGORY,
        group,
        _from_buildings(read),
        options=tuple(options),
        applies_when=_has_building,
        register="buildings",
    )


def _road_noise(subject: Subject) -> Decimal | None:
    """The step of the noise map as one number. Below its first step counts as the step under it, but only
    where the map has all roads. Elsewhere a street with much traffic can be missing from the map."""
    answer = subject.home.surroundings.noise
    if answer is None or answer.found is None:
        return None
    noise = answer.found
    if noise.road.day is not None:
        return Decimal(noise.road.day)
    return Decimal(FIRST_STEP - STEP) if noise.all_roads_mapped else None


_NOTES_OF_WATER = {
    OpenWaterType.LAKE: "Protected or not. A small garden pond is often missing on the map.",
    OpenWaterType.STREAM: "Protected or not, and not in a pipe. One at the edge of the plot is on the plot.",
}
_NOTE_OF_FOUND_WATER = "A model also looks for it in the text and the photos, which is less certain."
_NOTE_OF_NATURE = "From the register of protected nature (§ 3), which can lack a small pond or a ditch."


def _nature_near(subject: Subject) -> bool | None:
    answer = subject.home.surroundings.nature
    return answer.found.is_nearby if answer and answer.found else None


def _nature_share(subject: Subject) -> Decimal | None:
    answer = subject.home.surroundings.nature
    return answer.found.share if answer and answer.found else None


def _on_map(type_: OpenWaterType, *, on_plot: bool) -> Callable[[Subject], bool | None]:
    def value(subject: Subject) -> bool | None:
        answer = subject.home.surroundings.open_water
        return answer.found.has(type_, on_plot=on_plot) if answer and answer.found else None

    return value


def _water_on_plot(type_: OpenWaterType) -> Field:
    """What the user says, or else what the map has. A model adds what the map lacks, such as a small pond."""
    fact, on_map = FACTS[f"{type_}_on_plot"], _on_map(type_, on_plot=True)

    def value(subject: Subject) -> bool | None:
        known, read = on_map(subject), subject.home.facts.get(fact.key)
        if read is None or (known and read.source is not None):
            return known
        return bool(read.value)

    return Field(
        fact.key,
        fact.label,
        Kind.YES_NO,
        Group.LOCATION,
        value,
        "",
        Decimal(1),
        (0, 1),
        applies_when=_can_have_plot,
        register="open_water",
        in_register=on_map,
        note=f"{_NOTES_OF_WATER[type_]} {_NOTE_OF_FOUND_WATER}",
        is_fact=True,
    )


def _water_nearby(type_: OpenWaterType, label: str) -> Field:
    return Field(
        f"{type_}_nearby",
        label,
        Kind.YES_NO,
        Group.LOCATION,
        _on_map(type_, on_plot=False),
        "",
        Decimal(1),
        (0, 1),
        register="open_water",
        note=_NOTES_OF_WATER[type_],
    )


WEEKLY_TRAVEL, LONGEST_TRIP = "weekly_travel", "longest_trip"


def _travel_time(key: str, label: str, unit: str, typical: tuple[int, int], step: int, note: str) -> Field:
    return Field(
        key,
        label,
        Kind.NUMBER,
        Group.LOCATION,
        _calculated(key),
        unit,
        Decimal(step),
        typical,
        applies_when=lambda subject: subject.has_trips,
        is_whole=True,
        note=note,
    )


_KINDS_OF_PLACE = {
    PlaceKind.SHOP: "Supermarket",
    PlaceKind.SCHOOL: "School",
    PlaceKind.DAYCARE: "Daycare",
    PlaceKind.STATION: "Station",
    PlaceKind.PARK: "Park",
    PlaceKind.FOREST: "Forest",
    PlaceKind.COAST: "Coast",
    PlaceKind.LAKE: "Lake",
}


def distance_key(kind: PlaceKind) -> str:
    return f"{kind}_distance"


def _distance(kind: PlaceKind, label: str) -> Field:
    way = "The way on foot to the nearest" if kind in VISITED else "In a straight line to its edge"
    least = " A lake counts from 1 hectare." if kind is PlaceKind.LAKE else ""
    return Field(
        distance_key(kind),
        f"Distance to {label.lower()}",
        Kind.NUMBER,
        Group.LOCATION,
        _calculated(distance_key(kind)),
        "km",
        Decimal("0.1"),
        (0, 5),
        note=f"{way}, from OpenStreetMap.{least} Volunteers make it, so a place can be missing or closed.",
    )


def _is_apartment(subject: Subject) -> bool:
    return subject.home.home_type is HomeType.APARTMENT


def _has_building(subject: Subject) -> bool:
    return subject.home.home_type.has_building


def _is_shared(subject: Subject) -> bool:
    return subject.home.home_type.is_shared


def _is_house(subject: Subject) -> bool:
    return _has_building(subject) and not _is_shared(subject)


def _can_have_plot(subject: Subject) -> bool:
    return not _is_shared(subject) and not subject.home.fields.is_plot_shared


def _with_fact(key: str, stated: Stated | None = None) -> Callable[[Subject], Value | None]:
    """What the user says, or else a listing or a register, or else a model."""

    def value(subject: Subject) -> Value | None:
        fact = subject.home.facts.get(key)
        known = stated(subject.home.fields) if stated else None
        if fact is None or (known is not None and fact.source is not None):
            return known
        if isinstance(fact.value, (bool, str)):
            return fact.value
        return Decimal(fact.value)

    return value


_NOTE_OF_FACTS = "A model reads this in the text of the listing, so it can be wrong."
_NOTE_OF_SIGHTS = "A model sees this in the photos of the listing. That is less certain than a text."
_FACTS_ABOUT_CONDITION = {
    "condition",
    "kitchen_state",
    "bathroom_state",
    "roof_state",
    "floor_covering",
    "finish",
    "roof_year",
    "windows_year",
    "kitchen_year",
    "bathroom_year",
    "without_liability",
}
_KIND_OF_FACT = {
    FactKind.YES_NO: Kind.YES_NO,
    FactKind.CATEGORY: Kind.CATEGORY,
    FactKind.COUNT: Kind.NUMBER,
    FactKind.YEAR: Kind.NUMBER,
}


def _of_fact(fact: FactType, stated: Stated | None = None, fields: tuple[str, ...] = ()) -> Field:
    """Only a text or a photo can state a fact, unless `stated` reads it from the fields too."""
    key, is_year = fact.key, fact.kind is FactKind.YEAR
    note = _NOTE_OF_FACTS if fact.in_text else _NOTE_OF_SIGHTS
    return Field(
        key,
        fact.label,
        _KIND_OF_FACT[fact.kind],
        Group.CONDITION if key in _FACTS_ABOUT_CONDITION else Group.HOME,
        _with_fact(key, stated),
        "year" if is_year else "",
        Decimal(5 if is_year else 1),
        (1970, 2026) if is_year else (0, 6),
        options=tuple(option.value for option in fact.options),
        stated=stated,
        facts=fields,
        applies_when=lambda subject: subject.home.home_type in fact.home_types,
        is_whole=True,
        note=f"{fact.ask} {note}" if fact.is_own or not fact.in_text else note,
        is_fact=True,
        is_in_text=fact.in_text,
        is_own=fact.is_own,
    )


# The facts that a listing or a register can state too, so that their fields stand on their own.
_ALSO_STATED = {"has_lift", "has_covered_parking", "lake_on_plot", "stream_on_plot"}

_ENERGY_LABELS = ("A2020", "A2015", "A2010", "A", "B", "C", "D", "E", "F", "G")

FIELDS: dict[str, Field] = {
    entry.key: entry
    for entry in [
        _number("price", "Price", Group.COSTS, "kr.", (0, 8_000_000), 50_000),
        _number(
            "technical_price",
            "Technical price of a cooperative home",
            Group.COSTS,
            "kr.",
            (0, 8_000_000),
            50_000,
            only_for=HomeType.COOPERATIVE_HOME,
        ),
        _number(
            "price_per_m2",
            "Price per m²",
            Group.COSTS,
            "kr./m²",
            (0, 60_000),
            500,
            _price_per_m2,
            needs=("price", "technical_price", "living_area"),
            applies_when=_has_building,
        ),
        _number(
            "plot_price_per_m2",
            "Price per m² of a plot",
            Group.COSTS,
            "kr./m²",
            (0, 5_000),
            50,
            _price_per_m2,
            needs=("price", "plot_size"),
            only_for=HomeType.PLOT,
        ),
        _beside(
            Basis.SIMILAR,
            "price_vs_similar",
            "Price beside similar homes",
            "The price per m² beside homes of the same type, with a size within "
            f"{AREA_WITHIN:.0%}, and within {NEAR_KM:.0f} km.",
        ),
        _beside(
            Basis.POSTCODE,
            "price_vs_postcode",
            "Price beside the postcode",
            "The price per m² beside all homes of the same type in the postcode. Houses and terraced houses "
            "are compared with each other.",
        ),
        _number(
            "owner_cost",
            "Owner cost (ejerudgift)",
            Group.COSTS,
            "kr./month",
            (0, 8_000),
            100,
            _owner_cost,
            stated=_stored("owner_cost"),
            facts=("owner_cost",),
        ),
        _number(
            "association_fee",
            "Association fee, in the owner cost",
            Group.COSTS,
            "kr./month",
            (0, 5_000),
            100,
            applies_when=_is_apartment,
        ),
        _number(
            "monthly_cost",
            "Monthly cost",
            Group.COSTS,
            "kr./month",
            (0, 40_000),
            250,
            is_estimate=True,
            needs=("price", "owner_cost", "living_area", "heating"),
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
            applies_when=_has_building,
        ),
        _number(
            "heating_cost",
            "Heating cost",
            Group.COSTS,
            "kr./month",
            (0, 5_000),
            50,
            is_estimate=True,
            needs=("living_area", "heating"),
            applies_when=_has_building,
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
            is_whole=True,
        ),
        _number("living_area", "Living area", Group.HOME, "m²", (40, 300), 5, applies_when=_has_building),
        _number("plot_size", "Plot", Group.HOME, "m²", (0, 2_000), 50, applies_when=_can_have_plot),
        Field(
            "is_for_all_year",
            "Plot for a home all year",
            Kind.YES_NO,
            Group.HOME,
            _from_listing(_stored("is_for_all_year")),
            stated=_stored("is_for_all_year"),
            facts=("is_for_all_year",),
            only_for=HomeType.PLOT,
            note="No means a plot for a holiday home.",
        ),
        _number(
            "rooms",
            "Rooms",
            Group.HOME,
            "",
            (1, 10),
            is_whole=True,
            applies_when=_has_building,
        ),
        _number(
            "bathrooms",
            "Bathrooms",
            Group.HOME,
            "",
            (0, 4),
            is_whole=True,
            applies_when=_has_building,
        ),
        _number(
            "toilets",
            "Toilets",
            Group.HOME,
            "",
            (0, 4),
            is_whole=True,
            applies_when=_has_building,
        ),
        _number("floors", "Number of floors", Group.HOME, "", (1, 4), applies_when=_is_house, is_whole=True),
        _number(
            "floor",
            "Floor (ground floor is 0)",
            Group.HOME,
            "",
            (0, 6),
            applies_when=_is_shared,
            is_whole=True,
        ),
        _of_fact(FACTS["has_lift"], _stored("has_lift"), ("has_lift",)),
        _of_fact(
            FACTS["has_covered_parking"],
            lambda fields: bool(fields.covered_parking) or None,
            ("covered_parking",),
        ),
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
                applies_when=_has_building,
            )
            for kind, label in [(ParkingKind.GARAGE, "Garage"), (ParkingKind.CARPORT, "Carport")]
        ),
        _number(
            "covered_parking_area",
            "Garage and carport together",
            Group.HOME,
            "m²",
            (0, 80),
            5,
            stated=lambda fields: fields.parking_area(),
            facts=("covered_parking",),
            applies_when=_has_building,
        ),
        _number(
            "build_year",
            "Build year",
            Group.CONDITION,
            "year",
            (1850, 2026),
            5,
            is_whole=True,
            applies_when=_has_building,
        ),
        _number(
            "rebuilt_year",
            "Rebuilt or extended",
            Group.CONDITION,
            "year",
            (1950, 2026),
            5,
            is_whole=True,
            applies_when=_has_building,
        ),
        Field(
            "energy_label",
            "Energy label",
            Kind.CATEGORY,
            Group.CONDITION,
            _from_listing(_stored("energy_label")),
            options=_ENERGY_LABELS,
            stated=_stored("energy_label"),
            facts=("energy_label",),
            applies_when=_has_building,
        ),
        _of_building("heating", "Heating", Group.CONDITION, Heating, lambda found: found.main.heating),
        _of_building("roof", "Roof", Group.CONDITION, Roof, lambda found: found.main.roof),
        Field(
            "basement_area",
            "Basement",
            Kind.NUMBER,
            Group.HOME,
            _from_buildings(lambda found: found.basement),
            "m²",
            Decimal(5),
            (0, 120),
            applies_when=_is_house,
            register="buildings",
        ),
        Field(
            "road_noise",
            "Road noise",
            Kind.NUMBER,
            Group.LOCATION,
            _road_noise,
            "dB",
            Decimal(STEP),
            (50, 75),
            is_whole=True,
            note="The noise map has steps of 5 dB, and the number is where a step starts. 50 means below 55.",
            register="noise",
        ),
        _water_on_plot(OpenWaterType.LAKE),
        _water_nearby(OpenWaterType.LAKE, "Lake or pond within 100 m"),
        _water_on_plot(OpenWaterType.STREAM),
        _water_nearby(OpenWaterType.STREAM, "Stream within 100 m"),
        Field(
            "nature_share",
            "Protected nature, of the plot",
            Kind.NUMBER,
            Group.LOCATION,
            _nature_share,
            "%",
            Decimal(5),
            (0, 100),
            is_whole=True,
            applies_when=_can_have_plot,
            register="nature",
            note="Lakes, bogs, meadows, heaths and grassland. To change them, you need a permit. "
            + _NOTE_OF_NATURE,
        ),
        Field(
            "nature_nearby",
            "Protected nature within 100 m",
            Kind.YES_NO,
            Group.LOCATION,
            _nature_near,
            "",
            Decimal(1),
            (0, 1),
            register="nature",
            note="A lake, stream, bog, meadow, heath or grassland on the plot or within 100 m of it. "
            + _NOTE_OF_NATURE,
        ),
        _travel_time(
            WEEKLY_TRAVEL,
            "Weekly travel",
            "min/week",
            (0, 1_500),
            10,
            "All trips of the search, for all people together. Two adults in one car count twice. Times by "
            "car are without queues.",
        ),
        _travel_time(
            LONGEST_TRIP, "Longest trip", "min", (0, 90), 5, "The longest trip of the search, one time."
        ),
        *(_distance(kind, label) for kind, label in _KINDS_OF_PLACE.items()),
        *(_of_fact(fact) for key, fact in FACTS.items() if key not in _ALSO_STATED),
    ]
}


def fields_with(own: Iterable[FactType]) -> Mapping[str, Field]:
    """All fields, with those of the household last."""
    return FIELDS | {fact.key: _of_fact(fact) for fact in own}


def explain(field: Field) -> str:
    """One line about a field for a model."""
    match field.kind:
        case Kind.YES_NO:
            values = "yes/no"
        case Kind.CATEGORY:
            values = f"one of {', '.join(field.options)}"
        case Kind.NUMBER:
            low, high = field.typical
            values = f"a number in {field.unit or 'units'}, normally {low} to {high}"
    return f"- {field.key}: {field.label}, {values}. {field.note}".strip()
