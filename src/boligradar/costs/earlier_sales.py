"""Compares the asking price of a home with its last sale, and with how prices moved around it."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import NamedTuple

from boligradar.model import Home, HomeType, Sale

_DAYS_IN_YEAR = Decimal("365.25")


class SinceLastSale(NamedTuple):
    """Shares are of the price then: 0.5 is 50% more."""

    sale: Sale
    difference: Decimal  # kr.
    change: Decimal
    yearly: Decimal | None  # None for less than a year, because a yearly pace then says nothing
    market: Decimal | None  # how much prices in this part of the country rose in the same time
    market_until: str | None  # the last quarter that the index has, such as "2026K2"


def since_last_sale(home: Home, sales: Sequence[Sale], today: date) -> SinceLastSale | None:
    """None without a price, or without a normal sale."""
    price = home.fields.price
    last = max((one for one in sales if one.is_normal), key=lambda one: one.date, default=None)
    if price is None or last is None:
        return None
    ratio = price / last.price
    years = Decimal((today - last.date).days) / _DAYS_IN_YEAR
    market, until = _market(home, last.date)
    return SinceLastSale(
        sale=last,
        difference=price - last.price,
        change=ratio - 1,
        yearly=ratio ** (1 / years) - 1 if years >= 1 else None,
        market=market,
        market_until=until,
    )


def _market(home: Home, since: date) -> tuple[Decimal | None, str | None]:
    answer = home.surroundings.price_index
    if answer is None or answer.found is None:
        return None, None
    is_apartment = home.home_type is HomeType.APARTMENT
    index: Mapping[str, Decimal] = answer.found.apartments if is_apartment else answer.found.houses
    then, newest = index.get(quarter_of(since)), max(index, default=None)
    if not then or newest is None:
        return None, None
    return index[newest] / then - 1, newest


def quarter_of(day: date) -> str:
    """As Danmarks Statistik writes it. Such texts sort by time."""
    return f"{day.year}K{(day.month + 2) // 3}"
