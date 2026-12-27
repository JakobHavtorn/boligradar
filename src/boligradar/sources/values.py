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


def positive(value: Decimal) -> Decimal | None:
    """Zero means that nothing is stated."""
    return value if value > 0 else None


def danish_number(text: str | None) -> Decimal | None:
    """A Danish number, such as "2.195.000 kr." or "129,5 m²". Zero means that nothing is stated."""
    match = re.search(r"\d[\d.]*(?:,\d+)?", text or "")
    return positive(Decimal(match[0].replace(".", "").replace(",", "."))) if match else None


def json_number(value: Any) -> Decimal | None:
    """A number in the data of a page. Zero means that nothing is stated."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError("not a number")
    return positive(Decimal(str(value)))


def json_whole(value: Any) -> int | None:
    number = json_number(value)
    return None if number is None else int(number)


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
