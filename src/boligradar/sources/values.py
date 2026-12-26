"""Reads values that the pages of several agents write in the same way."""

from __future__ import annotations

import re
from decimal import Decimal

from selectolax.lexbor import LexborHTMLParser

# What Python raises when a value has another form than we expect, such as a text in place of a number.
UNEXPECTED_FORM = (ArithmeticError, AttributeError, LookupError, TypeError, ValueError)
_ENERGY_LABEL = re.compile(r"[A-G](\d{4})?")


def positive(value: Decimal) -> Decimal | None:
    """Zero means that nothing is stated."""
    return value if value > 0 else None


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
