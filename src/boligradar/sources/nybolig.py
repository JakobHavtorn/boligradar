"""Nybolig: the pages of the homes that the chain Nybolig sells.

The parsers take text and return typed values, without network access.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any, NamedTuple

from selectolax.lexbor import LexborHTMLParser

from boligradar.model import Address, HomeType, ListingDetails, ListingFields, ListingRef, Problem
from boligradar.sources.base import PageChanged, TermsCheck, WrongPage
from boligradar.sources.polite import PoliteClient
from boligradar.sources.sitemap import PageClient, Sitemap
from boligradar.sources.values import (
    UNEXPECTED_FORM,
    danish_number,
    energy_label,
    is_same_street,
    linked_data,
    plain_text,
    positive,
)

SITE = "https://www.nybolig.dk"
# The site has one sitemap file per home type.
_SITEMAPS = {
    HomeType.HOUSE: "/sitemaps/nybolig/cases-villa.xml",
    HomeType.TERRACED_HOUSE: "/sitemaps/nybolig/cases-terracedhouse.xml",
}
_CASE_LINK = re.compile(rf"{re.escape(SITE)}/[^?]*/(\w+)/?")
_LISTING_PAGE = "Nybolig's listing page"
_YEARS = re.compile(r"(\d{4})?\s*(?:/\s*(\d{4})?)?")


class Nybolig:
    name = "Nybolig"
    terms = TermsCheck(
        checked=date(2026, 12, 26),
        result="No terms for use of the website found, by a web search and through the links on its pages. "
        "robots.txt allows the listing pages and the sitemaps.",
    )
    reader_version = 2

    def __init__(self, client: PageClient | None = None) -> None:
        self._client: PageClient = client or PoliteClient(SITE)
        self._sitemaps = {
            home_type: Sitemap(self._client, path, _CASE_LINK) for home_type, path in _SITEMAPS.items()
        }

    def read(self, ref: ListingRef) -> ListingDetails | None:
        if ref.seller_listing is None or ref.seller_listing.source != self.name:
            raise ValueError("Nybolig has pages for its own homes only")
        case = ref.seller_listing.external_id
        link = self._sitemaps[ref.home_type].find(case)
        return parse_listing(self._client.get(link), link, case, ref.address) if link else None


def parse_listing(text: str, url: str, case: str, address: Address) -> ListingDetails:
    """The facts on the page of this case, and the parts of the page that look changed."""
    page = _Page.of(text)
    if page.case() != case or not page.is_at(address):
        raise WrongPage("Nybolig's page shows another home, or is no longer a listing page")
    read: dict[str, Any] = {}
    changed: dict[str, list[str]] = {}  # the facts that we could not read, by the part of the page
    for fact, find in _FACTS.items():
        try:
            read[fact] = find(page)
        except PageChanged as error:
            changed.setdefault(error.missing, []).append(fact)
        except UNEXPECTED_FORM:
            changed.setdefault(f"the value for {fact.replace('_', ' ')}", []).append(fact)
    body = read.pop("text", None)
    problems = tuple(Problem(part=part, facts=tuple(facts)) for part, facts in changed.items())
    return ListingDetails(fields=ListingFields(**read), text=body, url=url, problems=problems)


class _Table(NamedTuple):
    """Where a group of facts stands: a row for each fact, with a label and a value."""

    name: str
    rows: str  # the selector of a row
    known: frozenset[str]  # the labels that we have seen


_HOME = _Table(
    "the facts about the home",
    ".case-facts__box-inner-wrap",
    frozenset(
        {
            "Boligareal",
            "Kælderstørrelse",
            "Stue/Værelser",
            "Plan",
            "Bygget/Ombygget",
            "Grundstørrelse",
            "Energimærke",
            "Energiforbedring",
        }
    ),
)
_ECONOMY = _Table(
    'the table "Økonomien i boligen"',
    ".financial-detail__line-wrap",
    frozenset(
        {
            "Kontantpris",
            "Ejerudgift pr. md.",
            "Udbetaling",
            "Brutto ekskl. ejerudgift",
            "Netto ekskl. ejerudgift",
        }
    ),
)


class _Page(NamedTuple):
    tree: LexborHTMLParser
    linked: dict[str, dict[str, Any]]  # the JSON-LD blocks by type

    @classmethod
    def of(cls, text: str) -> _Page:
        tree = LexborHTMLParser(text)
        return cls(tree, linked_data(tree))

    def case(self) -> str | None:
        """The case number in the link that the page gives for itself."""
        canonical = self.tree.css_first('link[rel="canonical"]')
        match = _CASE_LINK.fullmatch((canonical.attributes.get("href") if canonical else None) or "")
        return match[1] if match else None

    def is_at(self, address: Address) -> bool:
        try:
            stated = self.data("mainEntity.address")
            return stated["postalCode"] == address.postcode and is_same_street(
                stated["streetAddress"], address.street
            )
        except (PageChanged, *UNEXPECTED_FORM):
            return False

    def data(self, path: str) -> Any:
        """The value in the page's JSON-LD at a path such as "mainEntity.address"."""
        value: Any = self.linked.get("RealEstateListing")
        for name in path.split("."):
            if not isinstance(value, dict) or name not in value:
                raise PageChanged(_LISTING_PAGE, f'"{path}"')
            value = value[name]
        return value

    def row(self, table: _Table, label: str, *, is_optional: bool = False) -> str | None:
        """The value beside this label. None when the page leaves the row out.

        All pages that we have seen have the row, unless it is optional. So when it is missing and the table
        has a label that we do not know, the row probably has a new name. That is a changed part.
        """
        rows = {}
        for row in self.tree.css(table.rows):
            cells = [cell.text(strip=True) for cell in row.css("span")]
            if len(cells) == 2:
                rows[cells[0].rstrip(": ")] = cells[1]
        if not rows:
            raise PageChanged(_LISTING_PAGE, table.name)
        if label not in rows and not is_optional and rows.keys() - table.known:
            raise PageChanged(_LISTING_PAGE, f'the row "{label}"')
        return rows.get(label)


def _number(text: str | None) -> Decimal | None:
    """Zero means that nothing is stated."""
    if text and not re.search(r"\d", text) and text != "-":
        raise ValueError("not a number")
    return danish_number(text)


def _whole(text: str | None) -> int | None:
    number = _number(text)
    return None if number is None else int(number)


def _rooms(page: _Page) -> int | None:
    """The total in the data. The row "Stue/Værelser" can say "0/0" for a home whose data has the rooms."""
    rooms = page.data("mainEntity.numberOfRooms")
    number = positive(Decimal(str(rooms))) if rooms is not None else None
    return None if number is None else int(number)


def _years(page: _Page) -> tuple[int | None, int | None]:
    """The build year and the year of rebuilding, from a value such as "1905/1965"."""
    label = "Bygget/Ombygget"
    match = _YEARS.fullmatch(page.row(_HOME, label) or "")
    if match is None:
        raise PageChanged(_LISTING_PAGE, f'the row "{label}"')
    built, rebuilt = (int(year or 0) or None for year in match.groups())
    return built, rebuilt


def _coordinate(page: _Page, name: str) -> float | None:
    place = page.tree.css_first(".map-thumb-wrap")
    if place is None or name not in place.attributes:
        raise PageChanged(_LISTING_PAGE, "the small map")
    return float(place.attributes[name] or 0) or None


def _posted(page: _Page) -> date | None:
    posted = page.data("datePosted")
    return date.fromisoformat(posted) if posted else None


def _text(page: _Page) -> str | None:
    """The page's own text. The copy in its data has no line breaks."""
    body = page.tree.css_first(".property-description__text-container .wysiwyg")
    if body is None:
        raise PageChanged(_LISTING_PAGE, "the text")
    title = page.tree.css_first(".property-description__text-container h2")
    parts = [title.text(strip=True) if title else None, plain_text(body.html)]
    return "\n\n".join(part for part in parts if part) or None


# How to read each listing field, and the text. The page does not state bathrooms or toilets, and we have
# not seen a row for a garage or carport. The text and the photos can name one, but that is not a fact.
_FACTS: dict[str, Callable[[_Page], object]] = {
    "price": lambda page: _number(page.row(_ECONOMY, "Kontantpris")),
    "owner_cost": lambda page: _number(page.row(_ECONOMY, "Ejerudgift pr. md.")),
    "living_area": lambda page: _number(page.row(_HOME, "Boligareal")),
    "plot_size": lambda page: _number(page.row(_HOME, "Grundstørrelse")),
    "rooms": _rooms,
    "floors": lambda page: _whole(page.row(_HOME, "Plan", is_optional=True)),
    "build_year": lambda page: _years(page)[0],
    "rebuilt_year": lambda page: _years(page)[1],
    "energy_label": lambda page: energy_label(page.row(_HOME, "Energimærke")),
    "latitude": lambda page: _coordinate(page, "data-lat"),
    "longitude": lambda page: _coordinate(page, "data-long"),
    "posted": _posted,
    "text": _text,
}
