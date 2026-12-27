"""Reads values that the pages of several agents write in the same way."""

from __future__ import annotations

import json
import re
from decimal import Decimal
from typing import Any

from selectolax.lexbor import LexborHTMLParser

# What Python raises when a value has another form than we expect, such as a text in place of a number.
UNEXPECTED_FORM = (ArithmeticError, AttributeError, LookupError, TypeError, ValueError)
_ENERGY_LABEL = re.compile(r"[A-G](\d{4})?")
_FLOOR = re.compile(r"(st|kld?|\d{1,2})\b", re.IGNORECASE)
_NAMED_FLOORS = {"st": 0, "kl": -1, "kld": -1}


def positive(value: Decimal) -> Decimal | None:
    """Zero means that nothing is stated."""
    return value if value > 0 else None


def danish_number(text: str | None) -> Decimal | None:
    """A Danish number, such as "2.195.000 kr." or "129,5 m²". Zero means that nothing is stated."""
    match = re.search(r"\d[\d.]*(?:,\d+)?", text or "")
    return positive(Decimal(match[0].replace(".", "").replace(",", "."))) if match else None


def energy_label(text: str | None) -> str | None:
    label = (text or "").strip().upper()
    return label if _ENERGY_LABEL.fullmatch(label) else None


def plain_text(source: str | None) -> str | None:
    """The text of a piece of HTML, with its line breaks."""
    if not source:
        return None
    with_lines = re.sub(r"<br\s*/?>|</(p|div|li)>", "\n", source)
    text = LexborHTMLParser(with_lines).text().replace("\xa0", " ")
    return re.sub(r"\n{3,}", "\n\n", text).strip() or None


def floor_number(text: str | None) -> int | None:
    """The number of a floor, such as "st.", "3." or "1. sal". The ground floor is 0, and the basement -1."""
    match = _FLOOR.match((text or "").strip())
    if match is None:
        return None
    name = match[1].lower()
    return _NAMED_FLOORS[name] if name in _NAMED_FLOORS else int(name)


def floor_in(street: str) -> int | None:
    """The floor in an address such as "Prøvevej 7, 2. tv.". None when the address names no floor."""
    floors = (floor_number(part) for part in street.split(",")[1:])
    return next((floor for floor in floors if floor is not None), None)


def street_in(full: str, postcode: str, city: str) -> str | None:
    """The street, number, floor and door in a text such as "Prøvevej 7, 2. tv., Landsby, 8000 Aarhus C".

    It leaves out the name of the village, because other sources do. None when the text has another end.
    """
    text = " ".join(full.split())
    end = f", {postcode} {' '.join(city.split())}"
    if not text.endswith(end):
        return None
    first, *rest = text.removesuffix(end).split(", ")
    return ", ".join([first, *(part for part in rest if _FLOOR.match(part))])


def is_same_street(one: str, other: str) -> bool:
    """Whether two texts name the same street, number, floor and door.

    Sources differ in spaces, points and capitals only.
    """
    return _letters(one) == _letters(other)


def _letters(street: str) -> str:
    return re.sub(r"[\W_]", "", street.casefold()).replace("aa", "å").replace("é", "e")


def linked_data(tree: LexborHTMLParser) -> dict[str, dict[str, Any]]:
    """The first JSON-LD block of each type. A block that we cannot read counts as missing."""
    found: dict[str, dict[str, Any]] = {}
    for script in tree.css('script[type="application/ld+json"]'):
        try:
            block = json.loads(script.text())
        except ValueError:
            continue
        if not isinstance(block, dict):
            continue
        kinds = block.get("@type", [])
        for kind in [kinds] if isinstance(kinds, str) else kinds:
            found.setdefault(kind, block)
    return found
