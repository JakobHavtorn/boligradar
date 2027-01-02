"""Reads values that the pages of several agents write in the same way."""

from __future__ import annotations

import json
import re
import unicodedata
from decimal import Decimal
from typing import Any
from urllib.parse import unquote

from selectolax.lexbor import LexborHTMLParser

from boligradar.model import ShopFacts
from boligradar.sources.base import PageChanged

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


def stated_number(text: str | None) -> Decimal | None:
    """Like `danish_number`, for a place that has a number or nothing. Another text raises an error."""
    if text and not re.search(r"\d", text) and text != "-":
        raise ValueError("not a number")
    return danish_number(text)


def stated_whole(text: str | None) -> int | None:
    number = stated_number(text)
    return None if number is None else int(number)


def yes_or_no(value: Any) -> bool | None:
    if value is None or isinstance(value, bool):
        return value
    raise TypeError("not a yes or no")


def link_form(text: str) -> str:
    """A text as the agents write it in a link: "Prøvevej 7 A" is "proevevej-7-a"."""
    letters = unicodedata.normalize("NFC", unquote(text)).casefold()
    for danish, plain in (("æ", "ae"), ("ø", "oe"), ("å", "aa")):
        letters = letters.replace(danish, plain)
    without_accents = unicodedata.normalize("NFKD", letters).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", without_accents).strip("-")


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
    return street_without_village(text.removesuffix(end))


def street_without_village(text: str) -> str:
    """The street, floor and door in a text such as "Prøvevej 7, 1. tv, Landsby".

    Other sources leave out the name of the village.
    """
    first, *rest = text.split(", ")
    return ", ".join([first, *(part for part in rest if _FLOOR.match(part))])


def is_same_address(one: str, other: str) -> bool:
    """Whether the street, number, floor and door in a page and in a result list can be the same.

    Sources differ in spaces, points and capitals. One of them can also leave out the door, or the floor and
    the door. The case number tells which home it is, so that is no reason to reject a page.
    """
    (house, inside), (other_house, other_inside) = _parts(one), _parts(other)
    return house == other_house and all(a == b for a, b in zip(inside, other_inside, strict=False))


def _parts(address: str) -> tuple[str, list[str]]:
    """The street with its number, and then the floor and the door."""
    house, _, inside = address.partition(",")
    return _letters(house), re.findall(r"\w+", inside.casefold())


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


def shop_facts(tree: LexborHTMLParser, email: str = "email") -> ShopFacts:
    """What the page of a shop states about the shop: its name and its own address.

    The chains hold a "RealEstateAgent" in the linked data of a shop's page, also inside a list or
    "@graph". `email` names where the address stands in it: "email" for most chains, and
    "contactPoint.email" for home. Raises `PageChanged` when the page states no shop in a known way.
    """
    page = "the page of the shop"
    try:
        agent = first_block(tree, "RealEstateAgent")
        at: Any = agent
        for part in email.split("."):
            at = at[part]
    except LookupError as error:
        raise PageChanged(page, f"the data of the shop: {error}") from error
    if not isinstance(at, str) or not at.strip():
        raise PageChanged(page, "the address of the shop")
    name = agent.get("name")
    return ShopFacts(
        name=name.strip() if isinstance(name, str) and name.strip() else None,
        email=" ".join(at.split()),
    )


def first_block(tree: LexborHTMLParser, kind: str) -> dict[str, Any]:
    """The first block of this kind in the linked data, also inside a list or "@graph".

    Raises `LookupError` when no block states the kind.
    """
    for script in tree.css('script[type="application/ld+json"]'):
        try:
            block = json.loads(script.text())
        except ValueError as error:
            raise LookupError("a block is not valid JSON") from error
        found = _of_kind(block, kind)
        if found is not None:
            return found
    raise LookupError(f'no "{kind}" in the linked data')


def _of_kind(block: Any, kind: str) -> dict[str, Any] | None:
    """The block of this kind, when this block or one inside it states the kind."""
    if isinstance(block, list):
        return next((found for one in block if (found := _of_kind(one, kind)) is not None), None)
    if not isinstance(block, dict):
        return None
    kinds = block.get("@type", [])
    if kind in ([kinds] if isinstance(kinds, str) else kinds):
        return block
    return _of_kind(block.get("@graph"), kind)
