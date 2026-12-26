"""What a user searches for: regions, home types and hard limits."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import Field as Constrained
from pydantic import PlainSerializer, StrictBool, model_validator

from boligradar.model import Area, AreaKind, Frozen, Home, HomeType
from boligradar.search.fields import Field, Kind
from boligradar.search.municipalities import MUNICIPALITIES


def plain_number(value: Decimal) -> int | float:
    """A number for JSON. Whole numbers stay whole."""
    return int(value) if value == value.to_integral_value() else float(value)


Number = Annotated[
    Decimal,
    Constrained(allow_inf_nan=False),
    PlainSerializer(plain_number, return_type=int | float, when_used="json"),
]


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


class IfUnknown(StrEnum):
    FLAG = "flag"
    """Keep the home, and say what is unknown."""
    KEEP = "keep"
    EXCLUDE = "exclude"


class Region(Frozen):
    """A named part of the country. A home is inside when one of its postcodes or municipalities fits."""

    name: str
    postcodes: tuple[Annotated[str, Constrained(pattern=r"^\d{4}$")], ...] = ()
    municipalities: tuple[str, ...] = ()
    """Official codes."""

    @property
    def areas(self) -> frozenset[Area]:
        return frozenset(
            [Area(kind=AreaKind.POSTCODE, code=code) for code in self.postcodes]
            + [Area(kind=AreaKind.MUNICIPALITY, code=code) for code in self.municipalities]
        )

    def contains(self, home: Home) -> bool:
        return home.address.postcode in self.postcodes or not self.areas.isdisjoint(home.areas)


class Limit(Frozen):
    field: str
    op: Op
    value: StrictBool | Number | tuple[str, ...] | None = None
    """None, or an empty list, means that the user has not set the limit yet. It then rules nothing out."""
    if_unknown: IfUnknown = IfUnknown.FLAG


class Sort(Frozen):
    field: str = "price"
    descending: bool = False


class Search(Frozen):
    name: Annotated[str, Constrained(min_length=1, max_length=80)]
    regions: tuple[Region, ...] = ()
    """Empty means every home that we have collected."""
    home_types: frozenset[HomeType] = frozenset()
    """Empty means all types."""
    must: tuple[Limit, ...] = ()
    sort: Sort = Sort()

    @model_validator(mode="after")
    def regions_have_their_own_names(self) -> Search:
        names = [region.name.casefold() for region in self.regions]
        if len(set(names)) != len(names):
            raise ValueError("two regions have the same name")
        return self


def problems(search: Search, fields: Mapping[str, Field]) -> list[str]:
    """What is wrong with a search, such as one from a file: unknown fields, or values that do not fit."""
    found = []
    for region in search.regions:
        found += [
            f"{code} is not a municipality code"
            for code in region.municipalities
            if code not in MUNICIPALITIES
        ]
    for limit in search.must:
        found += _limit_problems(limit, fields)
    if search.sort.field not in fields:
        found.append(f"cannot sort by {search.sort.field}")
    return found


def _limit_problems(limit: Limit, fields: Mapping[str, Field]) -> list[str]:
    field = fields.get(limit.field)
    if field is None:
        return [f"there is no field {limit.field}"]
    if limit.op not in OPERATORS[field.kind]:
        return [f"{field.label} does not support {limit.op}"]
    if limit.value is None:
        return []
    fits = {
        Kind.NUMBER: lambda value: isinstance(value, Decimal),
        Kind.CATEGORY: lambda value: isinstance(value, tuple) and set(value) <= set(field.options),
        Kind.YES_NO: lambda value: isinstance(value, bool),
    }
    return [] if fits[field.kind](limit.value) else [f"{field.label} cannot be {limit.value}"]
