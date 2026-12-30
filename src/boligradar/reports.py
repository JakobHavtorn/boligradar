"""Reads page 1 of a condition report or an electrical report: its kind, the period in which it is valid, and
the address and parcel of the home.

Page 1 of the official example of a condition report has the address, the period, the number of the report
and the parcel (matrikel and ejerlav). It has no case number of the estate agent. We have seen no example of
an electrical report, so this reads both in the same way, and the user confirms each file.
"""

from __future__ import annotations

import re
from datetime import date
from typing import NamedTuple

from boligradar.model import Address, DocumentKind, Parcel

_KINDS = (
    # The electrical report names the condition report, so it is looked for first.
    (DocumentKind.ELECTRICAL, re.compile(r"elinstallations\s*rapport", re.IGNORECASE)),
    (DocumentKind.CONDITION, re.compile(r"tilstands\s*rapport", re.IGNORECASE)),
)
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
    r"(\d{1,2})\s*[.\-/]\s*(\d{1,2})\s*[.\-/]\s*(\d{4})"
    r"|(\d{1,2})\.?\s+(" + "|".join(_MONTHS) + r")\s+(\d{4})",
    re.IGNORECASE,
)
_PERIOD = re.compile(r"gyldig|periode", re.IGNORECASE)
_PERIOD_WIDTH = 120  # characters after the label in which the two dates stand
_NUMBER = re.compile(r"rapport\s*(?:nummer|nr\.?)\s*:?\s*([A-Z0-9][A-Z0-9-]{3,})", re.IGNORECASE)


class FirstPage(NamedTuple):
    """What page 1 states. None where it does not say it in a form that we know."""

    kind: DocumentKind | None
    period: tuple[date | None, date | None]
    number: str | None


def read_first_page(text: str) -> FirstPage:
    kind = next((kind for kind, words in _KINDS if words.search(text)), None)
    number = _NUMBER.search(text)
    return FirstPage(kind, _period(text), number.group(1) if number else None)


def names_address(text: str, address: Address) -> bool:
    """Whether the page names the street, the house number and the postcode of this address."""
    street = re.escape(_plain(address.street.split(",")[0]))
    has_street = re.search(rf"(?<!\w){street}(?![\w-])", _plain(text)) is not None
    return has_street and re.search(rf"\b{address.postcode}\b", text) is not None


def names_parcel(text: str, parcels: tuple[Parcel, ...]) -> bool:
    """Whether the page names one of these parcels: its number and its district (ejerlav)."""
    plain = _plain(text)
    return any(
        re.search(rf"\b{re.escape(parcel.number.casefold())}\b", plain) and _plain(parcel.district) in plain
        for parcel in parcels
    )


def _period(text: str) -> tuple[date | None, date | None]:
    """The first two dates after the word for the period. Both None when the page does not show them."""
    for label in _PERIOD.finditer(text):
        days = [_day(one) for one in _DATE.finditer(text[label.end() : label.end() + _PERIOD_WIDTH])]
        found = [day for day in days if day]
        if found:
            return found[0], found[1] if len(found) > 1 else None
    return None, None


def _day(match: re.Match[str]) -> date | None:
    day, month, year = (
        (match[1], match[2], match[3])
        if match[1]
        else (match[4], str(_MONTHS.index(match[5].casefold()) + 1), match[6])
    )
    try:
        return date(int(year), int(month), int(day))
    except ValueError:
        return None


def _plain(text: str) -> str:
    """Lower case, with one space between words, so that line breaks and spaces of a PDF do not count."""
    return " ".join(text.casefold().replace(",", " ").split())
