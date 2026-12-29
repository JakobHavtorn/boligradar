"""Compares the price per m² of a home with the other homes for sale.

These are asking prices of today. We have no prices of sold homes.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal
from enum import StrEnum
from statistics import median
from typing import NamedTuple

from boligradar.model import Home, HomeType, Status

NEAR_KM = 2.0
AREA_WITHIN = Decimal("0.25")  # how much smaller or larger the living area of a similar home can be
LEAST_OTHERS = 5  # With fewer other homes, one unusual home would decide the median.

_KM_PER_DEGREE = 111.32  # of latitude. A degree of longitude is shorter by the cosine of the latitude.
# The side of a cell in degrees. A cell is at least `NEAR_KM` wide and high everywhere south of 58° north,
# which is all of Denmark. So the homes near a point are in its cell and the 8 cells around it.
_CELL_HEIGHT = NEAR_KM / _KM_PER_DEGREE
_CELL_WIDTH = _CELL_HEIGHT / math.cos(math.radians(58))


class Basis(StrEnum):
    """Which homes a price is compared with."""

    SIMILAR = "similar"  # the same type, a living area within 25%, and within 2 km
    POSTCODE = "postcode"  # all in the postcode of the same kind: houses and terraced houses together


class Gap(StrEnum):
    """Why there is no comparison."""

    # The price or the size of the home itself is unknown, or what a plot is for.
    NO_PRICE = "no_price"
    NO_PLACE = "no_place"  # we do not know where the home is
    TOO_FEW = "too_few"


class Comparison(NamedTuple):
    others: tuple[Home, ...]  # the homes that it is based on, also when they are too few
    median: Decimal | None  # their price per m²
    percent: Decimal | None  # How far the home is above that median. Negative when it is below.
    gap: Gap | None = None


def compared_price(home: Home) -> Decimal | None:
    """The price that is fair to compare. A low price of a share can hide a large debt."""
    fields = home.fields
    return fields.technical_price if home.home_type is HomeType.COOPERATIVE_HOME else fields.price


def compared_area(home: Home) -> Decimal | None:
    return home.fields.living_area if home.home_type.has_building else home.fields.plot_size


class _Offer(NamedTuple):
    """A home with what a comparison needs of it."""

    home: Home
    area: Decimal  # for a plot, its own size
    price_per_m2: Decimal
    point: tuple[float, float] | None  # latitude and longitude

    @classmethod
    def of(cls, home: Home) -> _Offer | None:
        price, area, position = compared_price(home), compared_area(home), home.position
        is_kind_unknown = not home.home_type.has_building and home.fields.is_for_all_year is None
        if not price or not area or is_kind_unknown:
            return None
        point = (position.latitude, position.longitude) if position else None
        return cls(home, area, price / area, point)


# Homes are compared with homes of the same kind. A plot for a holiday home is another kind than a plot for a
# home all year.
type _Kind = tuple[HomeType, bool | None]
type _Cell = tuple[_Kind, int, int]


def _kind(home: Home) -> _Kind:
    return home.home_type, home.fields.is_for_all_year


class Market:
    """The homes for sale, arranged so that the others near a home are found without looking at every home.

    It compares a home when somebody asks, and remembers the answer. So use a new one when the homes change.
    """

    def __init__(self, homes: Iterable[Home]) -> None:
        self._offers = {home.id: _Offer.of(home) for home in homes if home.status is Status.FOR_SALE}
        self._cells: dict[_Cell, list[_Offer]] = defaultdict(list)
        self._postcodes: dict[tuple[str, _Kind], list[_Offer]] = defaultdict(list)
        # In the order of the price per m², so that every selection of them is in that order too.
        known = sorted(filter(None, self._offers.values()), key=lambda offer: offer.price_per_m2)
        for offer in known:
            self._postcodes[_postcode(offer.home)].append(offer)
            if offer.point:
                self._cells[(_kind(offer.home), *_cell(offer.point))].append(offer)
        self._answers: dict[tuple[int, Basis], Comparison] = {}

    def compare(self, home: Home, basis: Basis) -> Comparison:
        """`home` can also be one that is no longer for sale."""
        key = (home.id, basis)
        if (answer := self._answers.get(key)) is None:
            answer = self._answers[key] = self._compare(home, basis)
        return answer

    def _compare(self, home: Home, basis: Basis) -> Comparison:
        own = self._offers.get(home.id) or _Offer.of(home)
        if own is None:
            return Comparison((), None, None, Gap.NO_PRICE)
        if basis is Basis.POSTCODE:
            found = self._postcodes.get(_postcode(home), [])
        elif own.point is None:
            return Comparison((), None, None, Gap.NO_PLACE)
        else:
            found = self._similar(own, own.point)
        # A possible duplicate can be the home itself, so it says nothing about other homes.
        same = {home.id, *home.possible_duplicates}
        others = [offer for offer in found if offer.home.id not in same]
        homes = tuple(offer.home for offer in others)
        if len(others) < LEAST_OTHERS:
            return Comparison(homes, None, None, Gap.TOO_FEW)
        middle = median(offer.price_per_m2 for offer in others)
        return Comparison(homes, middle, ((own.price_per_m2 / middle - 1) * 100).to_integral_value())

    def _similar(self, own: _Offer, point: tuple[float, float]) -> list[_Offer]:
        row, column = _cell(point)
        smallest, largest = own.area * (1 - AREA_WITHIN), own.area * (1 + AREA_WITHIN)
        found = [
            offer
            for near_row in range(row - 1, row + 2)
            for near_column in range(column - 1, column + 2)
            for offer in self._cells.get((_kind(own.home), near_row, near_column), ())
            if smallest <= offer.area <= largest and offer.point and _km(point, offer.point) <= NEAR_KM
        ]
        return sorted(found, key=lambda offer: offer.price_per_m2)


def _postcode(home: Home) -> tuple[str, _Kind]:
    """The homes in a postcode that are compared. Houses and terraced houses count as one type here."""
    home_type, use = _kind(home)
    return home.address.postcode, (HomeType.HOUSE if home_type is HomeType.TERRACED_HOUSE else home_type, use)


def _cell(point: tuple[float, float]) -> tuple[int, int]:
    return math.floor(point[0] / _CELL_HEIGHT), math.floor(point[1] / _CELL_WIDTH)


def _km(one: tuple[float, float], other: tuple[float, float]) -> float:
    """The distance in a straight line. For a few kilometres, the earth is flat enough."""
    north = one[0] - other[0]
    east = (one[1] - other[1]) * math.cos(math.radians(one[0]))
    return math.hypot(north, east) * _KM_PER_DEGREE


NOBODY = Market(())  # for a home that we look at without the others
