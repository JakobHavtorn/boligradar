"""Reads earlier sales from text that a person copied from a page of OIS.

The terms of OIS allow only single lookups by hand, so this module sends no request. The page has no
documented form. So this reads two usual forms: one sale on a line, and a label with its value beside or under
it. The person checks the result before it is stored.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from datetime import date
from decimal import Decimal
from enum import Enum, auto

from boligradar.model import Sale

_MONTHS = [
    "januar",
    "februar",
    "marts",
    "april",
    "maj",
    "juni",
    "juli",
    "august",
    "september",
    "oktober",
    "november",
    "december",
]
_DATE = re.compile(
    r"\b(?:(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})"
    r"|(?P<day2>\d{1,2})[-./](?P<month2>\d{1,2})[-./](?P<year2>\d{4})"
    rf"|(?P<day3>\d{{1,2}})\.? (?P<name>{'|'.join(_MONTHS)}) (?P<year3>\d{{4}}))\b",
    re.IGNORECASE,
)
# An amount has dots between its thousands, or "kr." beside it. So a number of a parcel is no amount.
_AMOUNT = re.compile(
    r"(?<![\d.,])(?:(?P<dots>\d{1,3}(?:\.\d{3})+)"
    r"|(?:kr\.?|DKK) ?(?P<after>\d{4,})|(?P<before>\d{4,}) ?(?:kr\b|DKK))"
    r"(?:,\d{2})?(?![\d.]\d)",
    re.IGNORECASE,
)
_SALES = re.compile(r"købesum|salgspris|\bsalg|handel|overdragelse", re.IGNORECASE)
_VALUATIONS = re.compile(r"vurdering|ejendomsværdi|grundværdi|\bskat|\blån\b|hæftelse", re.IGNORECASE)
_NOT_NORMAL = re.compile(
    r"famil|auktion|arv|gave|skifte|øvrig|\banden\b|\bandet\b|interesse|ikke almindelig", re.IGNORECASE
)
_AGREED = re.compile(r"aftale", re.IGNORECASE)
_LEAST = 1_000  # A smaller amount is a fee, or no real price.


class _Topic(Enum):
    SALES = auto()
    OTHER = auto()


def read_sales(text: str) -> list[Sale]:
    """The sales in the text, with the newest first. Empty when we find none."""
    found: dict[tuple[date, Decimal], Sale] = {}
    for date_, price, kind in _records(_about_sales(text.splitlines())):
        is_normal = not _NOT_NORMAL.search(kind)
        found[date_, price] = Sale(date=date_, price=price, is_normal=is_normal)
    return sorted(found.values(), key=lambda sale: sale.date, reverse=True)


def _about_sales(lines: Iterable[str]) -> Iterator[str]:
    """The same page has valuations, with a year and an amount too. Leave out what stands under them."""
    topic = _Topic.SALES
    for line in (" ".join(one.split()) for one in lines):
        if _SALES.search(line):
            topic = _Topic.SALES
        elif _VALUATIONS.search(line):
            topic = _Topic.OTHER
        if line and topic is _Topic.SALES:
            yield line


class _Record:
    """One sale that is spread over lines. Its labels tell where the next one starts."""

    def __init__(self) -> None:
        self.when: date | None = None
        self.price: Decimal | None = None
        self.words: list[str] = []
        self._is_agreed = False

    def add(self, line: str, words: str) -> None:
        if words:
            self.words.append(words)
        label = self.words[-1] if self.words else ""
        dates, amounts = _dates(line), _amounts(line)
        # The date of the agreement tells the price level. A sale has other dates too, such as the takeover.
        is_agreed = bool(_AGREED.search(label))
        if dates and (self.when is None or (is_agreed and not self._is_agreed)):
            self.when, self._is_agreed = dates[0], is_agreed
        if amounts and self.price is None:
            self.price = amounts[0]


def _records(lines: Iterable[str]) -> Iterator[tuple[date, Decimal, str]]:
    """The date, the price and all words of each sale."""
    records = [_Record()]
    for line in lines:
        dates, amounts = _dates(line), _amounts(line)
        if dates and amounts:
            yield dates[0], amounts[0], line
            continue
        words = _AMOUNT.sub("", _DATE.sub("", line)).strip(" :\t").lower()
        if words in records[-1].words:
            records.append(_Record())
        records[-1].add(line, words)
    for record in records:
        if record.when and record.price is not None:
            yield record.when, record.price, " ".join(record.words)


def _dates(line: str) -> list[date]:
    found = []
    for match in _DATE.finditer(line):
        part = match.groupdict()
        month = part["month"] or part["month2"] or _MONTHS.index(part["name"].lower()) + 1
        try:
            found.append(
                date(
                    int(part["year"] or part["year2"] or part["year3"]),
                    int(month),
                    int(part["day"] or part["day2"] or part["day3"]),
                )
            )
        except ValueError:  # such as 31-02-2020
            continue
    return found


def _amounts(line: str) -> list[Decimal]:
    texts = [one["dots"] or one["after"] or one["before"] for one in _AMOUNT.finditer(line)]
    amounts = [Decimal(text.replace(".", "")) for text in texts]
    return [one for one in amounts if one >= _LEAST]
