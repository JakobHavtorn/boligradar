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
    Buildings,
    Heating,
    Home,
    HomeType,
    ListingFields,
    OpenWaterType,
    ParkingKind,
    PlaceKind,
    Roof,
    Sentence,
    TextKey,
    in_english,
    sentence,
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
    # Why a calculated value is unknown, for the user, when its field cannot tell.
    reasons: Mapping[str, Sentence] = field(default_factory=dict)
    market: Market = NOBODY  # the homes for sale to compare with, also those that do not fit the search
    has_trips: bool = False  # whether the search has trips to calculate
    # All fields that a search can use now, also those of the household.
    fields: Mapping[str, Field] = field(default_factory=lambda: FIELDS)


@dataclass(frozen=True)
class Field:
    key: str
    label: Sentence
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
    note: Sentence = field(default_factory=lambda: sentence(TextKey.EMPTY))  # what the user must know
    # What the field measures, with its unit, so that the user can choose it before adding it.
    help: Sentence = field(default_factory=lambda: sentence(TextKey.EMPTY))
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


def _beside(basis: Basis, key: str, label: TextKey, note: TextKey, help: TextKey) -> Field:
    """How far the price per m² is above other homes, in percent. It is negative below them."""
    return Field(
        key,
        sentence(label),
        Kind.NUMBER,
        Group.COSTS,
        lambda subject: subject.market.compare(subject.home, basis).percent,
        "%",
        Decimal(5),
        (-50, 50),
        needs=("price", "technical_price", "living_area"),
        is_whole=True,
        compared_with=basis,
        note=sentence(note, f"{AREA_WITHIN:.0%}", f"{NEAR_KM:.0f}"),
        help=sentence(help),
    )


def _number(
    key: str,
    label: TextKey,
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
    *,
    help: TextKey,
) -> Field:
    """A number that a listing states, by default under the same key. An estimate is calculated instead."""
    if read is None and is_estimate:
        read = _calculated(key)
    elif read is None:
        stated, facts = stated or _stored(key), facts or (key,)
        read = _from_listing(stated)
    return Field(
        key,
        sentence(label),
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
        help=sentence(help),
    )


def _from_buildings(read: Callable[[Buildings], Value | None]) -> Callable[[Subject], Value | None]:
    """A value of the building register. Unknown until it has found the home."""

    def value(subject: Subject) -> Value | None:
        answer = subject.home.surroundings.buildings
        return read(answer.found) if answer and answer.found else None

    return value


def _of_building(
    key: str,
    label: TextKey,
    group: Group,
    options: Iterable[str],
    read: Callable[[Buildings], str | None],
    *,
    help: TextKey,
) -> Field:
    return Field(
        key,
        sentence(label),
        Kind.CATEGORY,
        group,
        _from_buildings(read),
        options=tuple(options),
        applies_when=_has_building,
        register="buildings",
        help=sentence(help),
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
    OpenWaterType.LAKE: TextKey.NOTE_LAKE_NEARBY,
    OpenWaterType.STREAM: TextKey.NOTE_STREAM_NEARBY,
}
_NOTES_OF_WATER_ON_PLOT = {
    OpenWaterType.LAKE: TextKey.NOTE_LAKE_ON_PLOT,
    OpenWaterType.STREAM: TextKey.NOTE_STREAM_ON_PLOT,
}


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


def _water_on_plot(type_: OpenWaterType, *, help: TextKey) -> Field:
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
        note=sentence(_NOTES_OF_WATER_ON_PLOT[type_]),
        help=sentence(help),
        is_fact=True,
    )


def _water_nearby(type_: OpenWaterType, label: TextKey, *, help: TextKey) -> Field:
    return Field(
        f"{type_}_nearby",
        sentence(label),
        Kind.YES_NO,
        Group.LOCATION,
        _on_map(type_, on_plot=False),
        "",
        Decimal(1),
        (0, 1),
        register="open_water",
        note=sentence(_NOTES_OF_WATER[type_]),
        help=sentence(help),
    )


WEEKLY_TRAVEL, LONGEST_TRIP = "weekly_travel", "longest_trip"


def _travel_time(
    key: str, label: TextKey, unit: str, typical: tuple[int, int], step: int, note: TextKey, *, help: TextKey
) -> Field:
    return Field(
        key,
        sentence(label),
        Kind.NUMBER,
        Group.LOCATION,
        _calculated(key),
        unit,
        Decimal(step),
        typical,
        applies_when=lambda subject: subject.has_trips,
        is_whole=True,
        note=sentence(note),
        help=sentence(help),
    )


_KINDS_OF_PLACE = {
    PlaceKind.SHOP: (TextKey.FIELD_SHOP_DISTANCE, TextKey.NOTE_DISTANCE_WALK, TextKey.HELP_SHOP_DISTANCE),
    PlaceKind.SCHOOL: (
        TextKey.FIELD_SCHOOL_DISTANCE,
        TextKey.NOTE_DISTANCE_WALK,
        TextKey.HELP_SCHOOL_DISTANCE,
    ),
    PlaceKind.DAYCARE: (
        TextKey.FIELD_DAYCARE_DISTANCE,
        TextKey.NOTE_DISTANCE_WALK,
        TextKey.HELP_DAYCARE_DISTANCE,
    ),
    PlaceKind.STATION: (
        TextKey.FIELD_STATION_DISTANCE,
        TextKey.NOTE_DISTANCE_WALK,
        TextKey.HELP_STATION_DISTANCE,
    ),
    PlaceKind.PARK: (TextKey.FIELD_PARK_DISTANCE, TextKey.NOTE_DISTANCE_WALK, TextKey.HELP_PARK_DISTANCE),
    PlaceKind.FOREST: (
        TextKey.FIELD_FOREST_DISTANCE,
        TextKey.NOTE_DISTANCE_STRAIGHT,
        TextKey.HELP_FOREST_DISTANCE,
    ),
    PlaceKind.COAST: (
        TextKey.FIELD_COAST_DISTANCE,
        TextKey.NOTE_DISTANCE_STRAIGHT,
        TextKey.HELP_COAST_DISTANCE,
    ),
    PlaceKind.LAKE: (TextKey.FIELD_LAKE_DISTANCE, TextKey.NOTE_DISTANCE_LAKE, TextKey.HELP_LAKE_DISTANCE),
}


def distance_key(kind: PlaceKind) -> str:
    return f"{kind}_distance"


def _distance(kind: PlaceKind, label: TextKey, note: TextKey, *, help: TextKey) -> Field:
    return Field(
        distance_key(kind),
        sentence(label),
        Kind.NUMBER,
        Group.LOCATION,
        _calculated(distance_key(kind)),
        "km",
        Decimal("0.1"),
        (0, 5),
        note=sentence(note),
        help=sentence(help),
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


_NOTE_OF_FACTS = TextKey.NOTE_FROM_TEXT
_NOTE_OF_SIGHTS = TextKey.NOTE_FROM_PHOTOS
# A fact that only a photo can state: its note says what the model must decide from the photos.
_PHOTO_NOTES = {
    "garage_placement": TextKey.NOTE_GARAGE_PLACEMENT,
    "kitchen_state": TextKey.NOTE_KITCHEN_STATE,
    "bathroom_state": TextKey.NOTE_BATHROOM_STATE,
    "floor_covering": TextKey.NOTE_FLOOR_COVERING,
    "finish": TextKey.NOTE_FINISH,
    "roof_state": TextKey.NOTE_ROOF_STATE,
    "daylight": TextKey.NOTE_DAYLIGHT,
    "bedroom_layout": TextKey.NOTE_BEDROOM_LAYOUT,
    "electrical_state": TextKey.NOTE_ELECTRICAL_STATE,
}
# What each fact measures, so that the user can choose it before adding it.
_HELP_OF_FACT = {
    "condition": TextKey.HELP_CONDITION,
    "roof_year": TextKey.HELP_ROOF_YEAR,
    "windows_year": TextKey.HELP_WINDOWS_YEAR,
    "kitchen_year": TextKey.HELP_KITCHEN_YEAR,
    "bathroom_year": TextKey.HELP_BATHROOM_YEAR,
    "bedrooms": TextKey.HELP_BEDROOMS,
    "home_office": TextKey.HELP_HOME_OFFICE,
    "guest_room": TextKey.HELP_GUEST_ROOM,
    "open_kitchen": TextKey.HELP_OPEN_KITCHEN,
    "utility_room": TextKey.HELP_UTILITY_ROOM,
    "on_one_floor": TextKey.HELP_ON_ONE_FLOOR,
    "garden_direction": TextKey.HELP_GARDEN_DIRECTION,
    "private_garden": TextKey.HELP_PRIVATE_GARDEN,
    "unused_attic": TextKey.HELP_UNUSED_ATTIC,
    "lake_on_plot": TextKey.HELP_LAKE_ON_PLOT,
    "stream_on_plot": TextKey.HELP_STREAM_ON_PLOT,
    "view": TextKey.HELP_VIEW,
    "balcony": TextKey.HELP_BALCONY,
    "balcony_direction": TextKey.HELP_BALCONY_DIRECTION,
    "has_lift": TextKey.HELP_HAS_LIFT,
    "without_liability": TextKey.HELP_WITHOUT_LIABILITY,
    "has_covered_parking": TextKey.HELP_HAS_COVERED_PARKING,
    "garage_placement": TextKey.HELP_GARAGE_PLACEMENT,
    "kitchen_state": TextKey.HELP_KITCHEN_STATE,
    "bathroom_state": TextKey.HELP_BATHROOM_STATE,
    "floor_covering": TextKey.HELP_FLOOR_COVERING,
    "finish": TextKey.HELP_FINISH,
    "roof_state": TextKey.HELP_ROOF_STATE,
    "daylight": TextKey.HELP_DAYLIGHT,
    "bedroom_layout": TextKey.HELP_BEDROOM_LAYOUT,
    "electrical_state": TextKey.HELP_ELECTRICAL_STATE,
}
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
    "electrical_state",
}
_KIND_OF_FACT = {
    FactKind.YES_NO: Kind.YES_NO,
    FactKind.CATEGORY: Kind.CATEGORY,
    FactKind.COUNT: Kind.NUMBER,
    FactKind.YEAR: Kind.NUMBER,
}


def _of_fact(fact: FactType, stated: Stated | None = None, fields: tuple[str, ...] = ()) -> Field:
    """Only a text or a photo can state a fact, unless `stated` reads it from the fields too."""
    key = fact.key
    if fact.is_own:
        note, help = sentence(TextKey.NOTE_OWN_QUESTION, fact.ask), sentence(TextKey.HELP_OWN, fact.ask)
    else:
        help = sentence(_HELP_OF_FACT[key])
        note = sentence(_PHOTO_NOTES[key]) if not fact.in_text else sentence(TextKey.NOTE_FROM_TEXT)
    return Field(
        key,
        fact.label,
        _KIND_OF_FACT[fact.kind],
        Group.CONDITION if key in _FACTS_ABOUT_CONDITION else Group.HOME,
        _with_fact(key, stated),
        "year" if fact.kind is FactKind.YEAR else "",
        Decimal(5 if fact.kind is FactKind.YEAR else 1),
        (1970, 2026) if fact.kind is FactKind.YEAR else (0, 6),
        options=tuple(option.value for option in fact.options),
        stated=stated,
        facts=fields,
        applies_when=lambda subject: subject.home.home_type in fact.home_types,
        is_whole=True,
        note=note,
        help=help,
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
        _number(
            "price", TextKey.FIELD_PRICE, Group.COSTS, "kr.", (0, 8_000_000), 50_000, help=TextKey.HELP_PRICE
        ),
        _number(
            "technical_price",
            TextKey.FIELD_TECHNICAL_PRICE,
            Group.COSTS,
            "kr.",
            (0, 8_000_000),
            50_000,
            only_for=HomeType.COOPERATIVE_HOME,
            help=TextKey.HELP_TECHNICAL_PRICE,
        ),
        _number(
            "price_per_m2",
            TextKey.FIELD_PRICE_PER_M2,
            Group.COSTS,
            "kr./m²",
            (0, 60_000),
            500,
            _price_per_m2,
            needs=("price", "technical_price", "living_area"),
            applies_when=_has_building,
            help=TextKey.HELP_PRICE_PER_M2,
        ),
        _number(
            "plot_price_per_m2",
            TextKey.FIELD_PLOT_PRICE_PER_M2,
            Group.COSTS,
            "kr./m²",
            (0, 5_000),
            50,
            _price_per_m2,
            needs=("price", "plot_size"),
            only_for=HomeType.PLOT,
            help=TextKey.HELP_PLOT_PRICE_PER_M2,
        ),
        _beside(
            Basis.SIMILAR,
            "price_vs_similar",
            TextKey.FIELD_PRICE_VS_SIMILAR,
            TextKey.NOTE_PRICE_VS_SIMILAR,
            TextKey.HELP_PRICE_VS_SIMILAR,
        ),
        _beside(
            Basis.POSTCODE,
            "price_vs_postcode",
            TextKey.FIELD_PRICE_VS_POSTCODE,
            TextKey.NOTE_PRICE_VS_POSTCODE,
            TextKey.HELP_PRICE_VS_POSTCODE,
        ),
        _number(
            "owner_cost",
            TextKey.FIELD_OWNER_COST,
            Group.COSTS,
            "kr./month",
            (0, 8_000),
            100,
            _owner_cost,
            stated=_stored("owner_cost"),
            facts=("owner_cost",),
            help=TextKey.HELP_OWNER_COST,
        ),
        _number(
            "association_fee",
            TextKey.FIELD_ASSOCIATION_FEE,
            Group.COSTS,
            "kr./month",
            (0, 5_000),
            100,
            applies_when=_is_apartment,
            help=TextKey.HELP_ASSOCIATION_FEE,
        ),
        _number(
            "monthly_cost",
            TextKey.FIELD_MONTHLY_COST,
            Group.COSTS,
            "kr./month",
            (0, 40_000),
            250,
            is_estimate=True,
            needs=("price", "owner_cost", "living_area", "heating"),
            help=TextKey.HELP_MONTHLY_COST,
        ),
        _number(
            "loan",
            TextKey.FIELD_LOAN,
            Group.COSTS,
            "kr.",
            (0, 8_000_000),
            50_000,
            is_estimate=True,
            needs=("price",),
            help=TextKey.HELP_LOAN,
        ),
        _number(
            "maintenance",
            TextKey.FIELD_MAINTENANCE,
            Group.COSTS,
            "kr./month",
            (0, 4_000),
            50,
            is_estimate=True,
            needs=("living_area",),
            applies_when=_has_building,
            help=TextKey.HELP_MAINTENANCE,
        ),
        _number(
            "heating_cost",
            TextKey.FIELD_HEATING_COST,
            Group.COSTS,
            "kr./month",
            (0, 5_000),
            50,
            is_estimate=True,
            needs=("living_area", "heating"),
            applies_when=_has_building,
            help=TextKey.HELP_HEATING_COST,
        ),
        _number(
            "days_on_market",
            TextKey.FIELD_DAYS_ON_MARKET,
            Group.COSTS,
            "days",
            (0, 365),
            5,
            _days_on_market,
            facts=("posted",),
            is_whole=True,
            help=TextKey.HELP_DAYS_ON_MARKET,
        ),
        _number(
            "living_area",
            TextKey.FIELD_LIVING_AREA,
            Group.HOME,
            "m²",
            (40, 300),
            5,
            applies_when=_has_building,
            help=TextKey.HELP_LIVING_AREA,
        ),
        _number(
            "plot_size",
            TextKey.FIELD_PLOT_SIZE,
            Group.HOME,
            "m²",
            (0, 2_000),
            50,
            applies_when=_can_have_plot,
            help=TextKey.HELP_PLOT_SIZE,
        ),
        Field(
            "is_for_all_year",
            sentence(TextKey.FIELD_IS_FOR_ALL_YEAR),
            Kind.YES_NO,
            Group.HOME,
            _from_listing(_stored("is_for_all_year")),
            stated=_stored("is_for_all_year"),
            facts=("is_for_all_year",),
            only_for=HomeType.PLOT,
            note=sentence(TextKey.NOTE_IS_FOR_ALL_YEAR),
            help=sentence(TextKey.HELP_IS_FOR_ALL_YEAR),
        ),
        _number(
            "rooms",
            TextKey.FIELD_ROOMS,
            Group.HOME,
            "",
            (1, 10),
            is_whole=True,
            applies_when=_has_building,
            help=TextKey.HELP_ROOMS,
        ),
        _number(
            "bathrooms",
            TextKey.FIELD_BATHROOMS,
            Group.HOME,
            "",
            (0, 4),
            is_whole=True,
            applies_when=_has_building,
            help=TextKey.HELP_BATHROOMS,
        ),
        _number(
            "toilets",
            TextKey.FIELD_TOILETS,
            Group.HOME,
            "",
            (0, 4),
            is_whole=True,
            applies_when=_has_building,
            help=TextKey.HELP_TOILETS,
        ),
        _number(
            "floors",
            TextKey.FIELD_FLOORS,
            Group.HOME,
            "",
            (1, 4),
            applies_when=_is_house,
            is_whole=True,
            help=TextKey.HELP_FLOORS,
        ),
        _number(
            "floor",
            TextKey.FIELD_FLOOR,
            Group.HOME,
            "",
            (0, 6),
            applies_when=_is_shared,
            is_whole=True,
            help=TextKey.HELP_FLOOR,
        ),
        _of_fact(FACTS["has_lift"], _stored("has_lift"), ("has_lift",)),
        _of_fact(
            FACTS["has_covered_parking"],
            lambda fields: bool(fields.covered_parking) or None,
            ("covered_parking",),
        ),
        _number(
            "own_rating",
            TextKey.FIELD_OWN_RATING,
            Group.HOME,
            "of 2",
            (0, 2),
            read=_calculated("own_rating"),
            help=TextKey.HELP_OWN_RATING,
        ),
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
                help=help,
            )
            for kind, label, help in [
                (ParkingKind.GARAGE, TextKey.FIELD_GARAGE_AREA, TextKey.HELP_GARAGE_AREA),
                (ParkingKind.CARPORT, TextKey.FIELD_CARPORT_AREA, TextKey.HELP_CARPORT_AREA),
            ]
        ),
        _number(
            "covered_parking_area",
            TextKey.FIELD_COVERED_PARKING_AREA,
            Group.HOME,
            "m²",
            (0, 80),
            5,
            stated=lambda fields: fields.parking_area(),
            facts=("covered_parking",),
            applies_when=_has_building,
            help=TextKey.HELP_COVERED_PARKING_AREA,
        ),
        _number(
            "build_year",
            TextKey.FIELD_BUILD_YEAR,
            Group.CONDITION,
            "year",
            (1850, 2026),
            5,
            is_whole=True,
            applies_when=_has_building,
            help=TextKey.HELP_BUILD_YEAR,
        ),
        _number(
            "rebuilt_year",
            TextKey.FIELD_REBUILT_YEAR,
            Group.CONDITION,
            "year",
            (1950, 2026),
            5,
            is_whole=True,
            applies_when=_has_building,
            help=TextKey.HELP_REBUILT_YEAR,
        ),
        Field(
            "energy_label",
            sentence(TextKey.FIELD_ENERGY_LABEL),
            Kind.CATEGORY,
            Group.CONDITION,
            _from_listing(_stored("energy_label")),
            options=_ENERGY_LABELS,
            stated=_stored("energy_label"),
            facts=("energy_label",),
            applies_when=_has_building,
            help=sentence(TextKey.HELP_ENERGY_LABEL),
        ),
        _of_building(
            "heating",
            TextKey.FIELD_HEATING,
            Group.CONDITION,
            Heating,
            lambda found: found.main.heating,
            help=TextKey.HELP_HEATING,
        ),
        _of_building(
            "roof",
            TextKey.FIELD_ROOF,
            Group.CONDITION,
            Roof,
            lambda found: found.main.roof,
            help=TextKey.HELP_ROOF,
        ),
        Field(
            "basement_area",
            sentence(TextKey.FIELD_BASEMENT_AREA),
            Kind.NUMBER,
            Group.HOME,
            _from_buildings(lambda found: found.basement),
            "m²",
            Decimal(5),
            (0, 120),
            applies_when=_is_house,
            register="buildings",
            help=sentence(TextKey.HELP_BASEMENT_AREA),
        ),
        Field(
            "road_noise",
            sentence(TextKey.FIELD_ROAD_NOISE),
            Kind.NUMBER,
            Group.LOCATION,
            _road_noise,
            "dB",
            Decimal(STEP),
            (50, 75),
            is_whole=True,
            note=sentence(TextKey.NOTE_ROAD_NOISE),
            register="noise",
            help=sentence(TextKey.HELP_ROAD_NOISE),
        ),
        _water_on_plot(OpenWaterType.LAKE, help=TextKey.HELP_LAKE_ON_PLOT),
        _water_nearby(OpenWaterType.LAKE, TextKey.FIELD_LAKE_NEARBY, help=TextKey.HELP_LAKE_NEARBY),
        _water_on_plot(OpenWaterType.STREAM, help=TextKey.HELP_STREAM_ON_PLOT),
        _water_nearby(OpenWaterType.STREAM, TextKey.FIELD_STREAM_NEARBY, help=TextKey.HELP_STREAM_NEARBY),
        Field(
            "nature_share",
            sentence(TextKey.FIELD_NATURE_SHARE),
            Kind.NUMBER,
            Group.LOCATION,
            _nature_share,
            "%",
            Decimal(5),
            (0, 100),
            is_whole=True,
            applies_when=_can_have_plot,
            register="nature",
            note=sentence(TextKey.NOTE_NATURE_SHARE),
            help=sentence(TextKey.HELP_NATURE_SHARE),
        ),
        Field(
            "nature_nearby",
            sentence(TextKey.FIELD_NATURE_NEARBY),
            Kind.YES_NO,
            Group.LOCATION,
            _nature_near,
            "",
            Decimal(1),
            (0, 1),
            register="nature",
            note=sentence(TextKey.NOTE_NATURE_NEARBY),
            help=sentence(TextKey.HELP_NATURE_NEARBY),
        ),
        _travel_time(
            WEEKLY_TRAVEL,
            TextKey.FIELD_WEEKLY_TRAVEL,
            "min/week",
            (0, 1_500),
            10,
            TextKey.NOTE_WEEKLY_TRAVEL,
            help=TextKey.HELP_WEEKLY_TRAVEL,
        ),
        _travel_time(
            LONGEST_TRIP,
            TextKey.FIELD_LONGEST_TRIP,
            "min",
            (0, 90),
            5,
            TextKey.NOTE_LONGEST_TRIP,
            help=TextKey.HELP_LONGEST_TRIP,
        ),
        *(_distance(kind, label, note, help=help) for kind, (label, note, help) in _KINDS_OF_PLACE.items()),
        *(_of_fact(fact) for key, fact in FACTS.items() if key not in _ALSO_STATED),
    ]
}


def fields_with(own: Iterable[FactType]) -> Mapping[str, Field]:
    """All fields, with those of the household last."""
    return FIELDS | {fact.key: _of_fact(fact) for fact in own}


_SOURCE_OF_REGISTER = {
    "buildings": TextKey.HELP_SOURCE_BUILDINGS,
    "noise": TextKey.HELP_SOURCE_NOISE,
    "nature": TextKey.HELP_SOURCE_NATURE,
    "open_water": TextKey.HELP_SOURCE_WATER,
}


def help_parts(field: Field) -> tuple[Sentence, ...]:
    """What the page shows about a field before the user adds it: what it measures, its source, and whether
    it is an estimate."""
    if field.register is not None and field.stated is None:
        source = sentence(_SOURCE_OF_REGISTER[field.register])
    elif field.stated is not None:
        source = sentence(TextKey.HELP_SOURCE_LISTING)
    elif field.is_only_from_model:
        source = sentence(TextKey.NOTE_FROM_TEXT if field.is_in_text else TextKey.NOTE_FROM_PHOTOS)
    else:
        source = sentence(TextKey.HELP_SOURCE_CALCULATION)
    parts = (field.help, source)
    return (*parts, sentence(TextKey.HELP_ESTIMATE)) if field.is_estimate else parts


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
    return f"- {field.key}: {in_english(field.label)}, {values}. {in_english(field.note)}".strip()
