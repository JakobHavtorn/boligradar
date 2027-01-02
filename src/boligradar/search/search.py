"""What a user searches for: regions, home types and hard limits."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BeforeValidator, StrictBool, model_validator
from pydantic import Field as Constrained

from boligradar.model import (
    DEFAULT_HOME_TYPES,
    Area,
    AreaKind,
    Budget,
    Frozen,
    Home,
    HomeType,
    IfUnknown,
    Number,
    PerhapsGone,
    Travel,
    in_english,
)
from boligradar.search.drawing import MOST_CORNERS, Shape, crosses_itself, is_inside
from boligradar.search.fields import Field, Group, Kind
from boligradar.search.municipalities import MUNICIPALITIES


class Op(StrEnum):
    EQUAL = "="
    AT_MOST = "<="
    AT_LEAST = ">="
    IN = "in"
    NOT_IN = "not_in"


OPERATORS = {
    Kind.NUMBER: (Op.AT_MOST, Op.AT_LEAST, Op.EQUAL),
    Kind.CATEGORY: (Op.IN, Op.NOT_IN),
    Kind.YES_NO: (Op.EQUAL,),
}


class Region(Frozen):
    """A named part of the country.

    A home is inside when one of its postcodes or municipalities fits. With a drawing, the postcodes only say
    what to collect, and the drawing decides which homes are inside.
    """

    name: str
    postcodes: tuple[Annotated[str, Constrained(pattern=r"^\d{4}$")], ...] = ()
    municipalities: tuple[str, ...] = ()  # official codes
    drawing: Shape | None = None  # what the user drew on the map. It touches all of `postcodes`.

    @model_validator(mode="after")
    def drawing_has_postcodes(self) -> Region:
        if self.drawing is not None:
            if not 3 <= len(self.drawing) <= MOST_CORNERS:
                raise ValueError(f"a drawing has 3 to {MOST_CORNERS} corners")
            if not self.postcodes or self.municipalities:
                raise ValueError("a drawn region has the postcodes that it touches, and no municipalities")
        return self

    @property
    def areas(self) -> frozenset[Area]:
        return frozenset(
            [Area(kind=AreaKind.POSTCODE, code=code) for code in self.postcodes]
            + [Area(kind=AreaKind.MUNICIPALITY, code=code) for code in self.municipalities]
        )

    def contains(self, home: Home) -> bool | None:
        """None when the region is drawn, and we do not know where in its postcodes the home is."""
        if self.drawing is not None:
            if position := home.position:
                return is_inside(self.drawing, (position.longitude, position.latitude))
            return None if home.address.postcode in self.postcodes else False
        return home.address.postcode in self.postcodes or not self.areas.isdisjoint(home.areas)


class Limit(Frozen):
    field: str
    op: Op
    # None, or an empty list, means that the user has not set the limit yet. It then rules nothing out.
    value: StrictBool | Number | tuple[str, ...] | None = None
    if_unknown: IfUnknown = IfUnknown.FLAG


Weight = Annotated[int, Constrained(ge=1, le=5)]
NORMAL_WEIGHT = 3


class Wish(Frozen):
    """Something nice to have.

    It has one form: a value that holds or not, a best and a worst number, or a good range. The options of a
    category can also give a part of the points.
    """

    field: str
    weight: Weight = NORMAL_WEIGHT  # from 1 to 5
    op: Op = Op.EQUAL
    value: StrictBool | tuple[str, ...] | None = None
    # The percentage of the points for an option of a category that is good, but not the best.
    partly: Mapping[str, Annotated[int, Constrained(ge=1, le=99)]] = {}
    # The number with full points. It can be below `worst`, for something to avoid.
    ideal: Number | None = None
    worst: Number | None = None
    good: tuple[Number, Number] | None = None
    # Where a good range falls to no points. The default is half the lower and double the upper value.
    zero: tuple[Number, Number] | None = None

    @model_validator(mode="after")
    def has_one_form(self) -> Wish:
        if (self.ideal is None) != (self.worst is None):
            raise ValueError("a number wish needs both ideal and worst")
        if sum(form is not None for form in (self.value, self.ideal, self.good)) > 1:
            raise ValueError("a wish has a value, or ideal and worst, or a good range")
        if self.good and self.good[0] > self.good[1]:
            raise ValueError("a good range starts with its lower value")
        if self.zero and not (self.good and self.zero[0] <= self.good[0] and self.good[1] <= self.zero[1]):
            raise ValueError("zero needs a good range inside it")
        return self

    @property
    def is_set(self) -> bool:
        """Whether the user has chosen what to wish for."""
        return (
            self.ideal is not None
            or self.good is not None
            or self.value not in (None, ())
            or bool(self.partly)
        )


SCORE = "score"
BEST_SCORE = "best_score"
TAG = "tag"  # the names of the marks of the user, which the caller passes to the evaluation


class Sort(Frozen):
    field: str = "price"  # a field, `SCORE`, `BEST_SCORE` or `TAG`
    descending: bool = False


def _named(home_types: object) -> object:
    return home_types or DEFAULT_HOME_TYPES


# Searches and files from before there were apartments can have an empty list. It meant all types then.
HomeTypes = Annotated[frozenset[HomeType], BeforeValidator(_named)]


class Search(Frozen):
    name: Annotated[str, Constrained(min_length=1, max_length=80)]
    regions: tuple[Region, ...] = ()  # empty means every home that we have collected
    home_types: HomeTypes = DEFAULT_HOME_TYPES
    must: tuple[Limit, ...] = ()
    wishes: tuple[Wish, ...] = ()
    group_weights: Mapping[Group, Weight] = {}  # a group without a weight has the normal weight
    budget: Budget = Budget()
    travel: Travel = Travel()
    sort: Sort = Sort()
    reads_texts: bool = True  # whether a model that is on reads its homes without a press
    # What to do with a home that the site of its seller no longer shows, while an index lists it.
    perhaps_gone: PerhapsGone = PerhapsGone.MARK

    @model_validator(mode="after")
    def regions_have_their_own_names(self) -> Search:
        names = [region.name.casefold() for region in self.regions]
        if len(set(names)) != len(names):
            raise ValueError("two regions have the same name")
        return self

    @property
    def scored_wishes(self) -> tuple[Wish, ...]:
        """The wishes that count. One that the user has not filled in yet does not."""
        return tuple(wish for wish in self.wishes if wish.is_set)

    @property
    def areas(self) -> frozenset[Area]:
        """What a source must search to find the homes of all regions."""
        return frozenset(area for region in self.regions for area in region.areas)

    def group_weight(self, group: Group) -> int:
        return self.group_weights.get(group, NORMAL_WEIGHT)


def uses_field(search: Search, key: str) -> bool:
    limits, wishes = (one.field for one in search.must), (one.field for one in search.wishes)
    return key in (search.sort.field, *limits, *wishes)


def without_field(search: Search, key: str) -> Search:
    """The search after a field is gone."""
    changed = {
        "must": tuple(one for one in search.must if one.field != key),
        "wishes": tuple(one for one in search.wishes if one.field != key),
        "sort": Sort() if search.sort.field == key else search.sort,
    }
    return search.model_copy(update=changed)


def with_known_fields(search: Search, fields: Mapping[str, Field]) -> Search:
    """The search without the fields that are gone, such as the answer to a question that is removed."""
    used = [search.sort.field, *(one.field for one in search.must), *(one.field for one in search.wishes)]
    for key in used:
        if key not in (*fields, SCORE, BEST_SCORE):
            search = without_field(search, key)
    return search


def problems(search: Search, fields: Mapping[str, Field], people: Collection[str] = ()) -> list[str]:
    """What is wrong with a search, such as one from a file: unknown fields, or values that do not fit.

    `people` are the names of the household.
    """
    found = [
        f"{person} in the trip {trip.name} is not one of the people in the settings"
        for trip in search.travel.trips
        for person in trip.people
        if person not in people
    ]
    for region in search.regions:
        found += [
            f"{code} is not a municipality code"
            for code in region.municipalities
            if code not in MUNICIPALITIES
        ]
        if region.drawing and crosses_itself(region.drawing):
            found.append(f"the drawing of {region.name} crosses itself")
    for limit in search.must:
        found += _limit_problems(limit, fields)
    for wish in search.wishes:
        found += _wish_problems(wish, fields)
    if search.sort.field not in (*fields, SCORE, BEST_SCORE, TAG):
        found.append(f"cannot sort by {search.sort.field}")
    return found


def _limit_problems(limit: Limit, fields: Mapping[str, Field]) -> list[str]:
    field = fields.get(limit.field)
    if field is None:
        return [f"there is no field {limit.field}"]
    if limit.op not in OPERATORS[field.kind]:
        return [f"{in_english(field.label)} does not support {limit.op}"]
    if limit.value is None:
        return []
    fits = {
        Kind.NUMBER: lambda value: isinstance(value, Decimal),
        Kind.CATEGORY: lambda value: isinstance(value, tuple) and set(value) <= set(field.options),
        Kind.YES_NO: lambda value: isinstance(value, bool),
    }
    return [] if fits[field.kind](limit.value) else [f"{in_english(field.label)} cannot be {limit.value}"]


def _wish_problems(wish: Wish, fields: Mapping[str, Field]) -> list[str]:
    field = fields.get(wish.field)
    if field is None:
        return [f"there is no field {wish.field}"]
    if not wish.is_set:
        return []
    fits = {
        Kind.NUMBER: wish.value is None and not wish.partly,
        Kind.CATEGORY: isinstance(wish.value, tuple)
        and {*wish.value, *wish.partly} <= set(field.options)
        and wish.op in OPERATORS[Kind.CATEGORY],
        Kind.YES_NO: isinstance(wish.value, bool) and not wish.partly,
    }
    return [] if fits[field.kind] else [f"the wish for {in_english(field.label)} does not fit its field"]
