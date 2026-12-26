"""danbolig: an index of homes from many agents, and the pages of the homes that it sells itself.

The parsers take text and return typed values, without network access.
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Callable, Iterator
from datetime import date, datetime
from decimal import Decimal
from typing import Any, NamedTuple, Protocol

from selectolax.lexbor import LexborHTMLParser

from boligradar.model import (
    Address,
    Area,
    AreaKind,
    CoveredParking,
    HomeType,
    ListingDetails,
    ListingFields,
    ListingId,
    ListingRef,
    ParkingKind,
    Problem,
    Status,
    UnreadableEntry,
)
from boligradar.sources.base import PageChanged, SourceError, TermsCheck, WrongPage
from boligradar.sources.polite import PoliteClient
from boligradar.sources.values import UNEXPECTED_FORM, energy_label, plain_text, positive

SITE = "https://danbolig.dk"
_SEARCH = "/api/v1/properties/list"
_FILTERS = {AreaKind.POSTCODE: "ZipcodeString", AreaKind.MUNICIPALITY: "District"}
_HOME_TYPES = {"Villa": HomeType.HOUSE, "Rækkehus": HomeType.TERRACED_HOUSE}
_PARKING = {"Garage": ParkingKind.GARAGE, "Carport": ParkingKind.CARPORT}
# The end of another agent's case number names its chain. Only endings that we have seen are here.
_AGENTS = {"hom": "home", "est": "Estate", "nyb": "Nybolig"}
# Where another agent's own case number stands in danbolig's.
_SELLER_CASES = {"home": re.compile(r"(\d{10})\d*hom")}
_ECONOMY_LABEL = re.compile(r">\s*(Kontantpris|Ejerudgift)\s*:?\s*<")
_AMOUNT = re.compile(r"\d\s*(kr|DKK)\b|\b(kr\.?|DKK)\s*\d", re.IGNORECASE)
# Homes can appear or disappear while we read the pages, so a few may be missing from the total.
_TOLERATED_LOSS = 0.05


class SearchPage(NamedTuple):
    total: int  # how many homes of any type the whole search has
    shown: int  # how many homes of any type this page has
    homes: list[ListingRef | UnreadableEntry]  # the homes on this page, without those of a type we do not use


class Client(Protocol):
    def get(self, path: str) -> str: ...

    def post(self, path: str, body: object) -> str: ...


class Danbolig:
    name = "danbolig"
    terms = TermsCheck(
        checked=date(2026, 12, 25),
        result="No terms for use of the website found, by a web search and through the links on its pages. "
        "robots.txt allows the search and the listing pages.",
    )

    reader_version = 1

    def __init__(self, client: Client | None = None) -> None:
        self._client: Client = client or PoliteClient(SITE)

    def search(self, area: Area, home_types: set[HomeType]) -> Iterator[ListingRef | UnreadableEntry]:
        seen = 0
        number = 1
        while True:
            body = {
                "filters": [{"key": _FILTERS[area.kind], "value": area.code}],
                "orderBy": "relevant",
                "page": number,
            }
            page = parse_search(self._client.post(_SEARCH, body))
            for home in page.homes:
                if isinstance(home, UnreadableEntry) or home.home_type in home_types:
                    yield home
            seen += page.shown
            if seen >= page.total:
                return
            if page.shown == 0:
                if page.total - seen > max(2, page.total * _TOLERATED_LOSS):
                    raise SourceError(f"danbolig announced {page.total} homes in {area}, but showed {seen}")
                return
            number += 1

    def read(self, ref: ListingRef) -> ListingDetails:
        if not (ref.own and ref.source == self.name):
            raise ValueError("only danbolig's own listings have a page there")
        return parse_listing(self._client.get(ref.url), ref.url)


def parse_search(text: str) -> SearchPage:
    page = "danbolig's search result"
    answer = _json(text, page)
    total = _need(answer, "totalCount", page)
    if total == 0:
        return SearchPage(0, 0, [])
    items = _need(answer, "data", page)
    entries = [item for item in items if item.get("responseType") == "property"]
    homes = [_entry(item, page) for item in entries]
    return SearchPage(total, len(entries), [home for home in homes if home])


def _entry(item: dict[str, Any], page: str) -> ListingRef | UnreadableEntry | None:
    """One home of the result list. None when its type is not one of ours."""
    try:
        return _listing_ref(_need(item, "data", page), page)
    except PageChanged as error:
        reason = f"{error.missing} is missing"
    except UNEXPECTED_FORM:
        reason = "a value has an unexpected form"
    try:
        return UnreadableEntry(external_id=_external_id(item["data"], page), reason=reason)
    except (PageChanged, *UNEXPECTED_FORM):
        return UnreadableEntry(external_id=None, reason=reason)


def _external_id(home: dict[str, Any], page: str) -> str:
    return f"{_need(home, 'propertyId', page)}-{_need(home, 'brokerId', page)}"


def _listing_ref(home: dict[str, Any], page: str) -> ListingRef | None:
    # A combined type, such as "Villa / Fritidsbolig", counts as its first part.
    home_type = _HOME_TYPES.get(_need(home, "type", page).split("/")[0].strip())
    if home_type is None:
        return None
    facts = {fact["name"]: html.unescape(fact["value"]) for fact in _need(home, "factsDesktop", page)}
    case = _need(home, "propertyId", page)
    agent = Danbolig.name if _need(home, "isDanbolig", page) else _AGENTS.get(case[-3:])
    url = _need(home, "url", page)
    return ListingRef(
        source=Danbolig.name,
        external_id=_external_id(home, page),
        url=SITE + url if url.startswith("/") else url,
        seller_listing=_seller_listing(agent, case, _external_id(home, page)),
        agent=agent,
        address=Address(
            street=_need(home, "address", page).strip(),
            postcode=f"{_need(home, 'zipCode', page):04}",
            city=_need(home, "city", page),
        ),
        home_type=home_type,
        status=Status.SOLD if _need(home, "isSold", page) else Status.FOR_SALE,
        fields=ListingFields(
            price=positive(Decimal(f"{_need(home, 'price', page):.0f}")),
            living_area=_number(facts.get("LivingAreaM2")),
            plot_size=_number(facts.get("GroundAreaM2")),
            rooms=_whole(facts.get("Rooms")),
            energy_label=energy_label(facts.get("EnergyLabel")),
        ),
    )


def _seller_listing(agent: str | None, case: str, external_id: str) -> ListingId | None:
    """The listing of the selling agent, when danbolig's case number tells which one it is."""
    if agent == Danbolig.name:
        return ListingId(source=Danbolig.name, external_id=external_id)
    pattern = _SELLER_CASES.get(agent or "")
    match = pattern.fullmatch(case) if pattern else None
    return ListingId(source=agent, external_id=match[1]) if agent and match else None


def parse_listing(text: str, url: str) -> ListingDetails:
    """The facts on the page of the listing with this link, and the parts of the page that look changed."""
    tree = LexborHTMLParser(text)
    page = _ListingPage(text, tree, _linked_data(tree))
    if _case_number(_own_link(page)) != _case_number(url):
        raise WrongPage("danbolig's page shows another home, or is no longer a listing page")
    fields, problems = ListingFields(), []
    for part in _PARTS:
        try:
            fields = part.read(page).completed_by(fields)
        except PageChanged as error:
            problems.append(Problem(part=error.missing, facts=part.facts))
        except UNEXPECTED_FORM:
            problems.append(Problem(part=part.name, facts=part.facts))
    if "product" not in page.linked:
        problems.append(Problem(part='"product"', facts=("text",)))
    description = page.linked.get("product", {}).get("description")
    return ListingDetails(fields=fields, text=plain_text(description), problems=tuple(problems))


class _ListingPage(NamedTuple):
    text: str
    tree: LexborHTMLParser
    linked: dict[str, dict[str, Any]]  # the JSON-LD blocks by type


_LISTING_PAGE = "danbolig's listing page"


def _own_link(page: _ListingPage) -> str:
    """The link that the page gives for itself. It is empty when the page gives none."""
    canonical = page.tree.css_first('link[rel="canonical"]')
    link = canonical.attributes.get("href") if canonical else None
    return link or str(page.linked.get("RealEstateListing", {}).get("url") or "")


def _case_number(url: str) -> str:
    """The last part of a listing's link."""
    return url.rstrip("/").rpartition("/")[2]


def _read_home(page: _ListingPage) -> ListingFields:
    rows = _table(page.tree, "Boligfakta", _LISTING_PAGE)
    facts = dict(rows)
    return ListingFields(
        living_area=_number(facts.get("Boligareal")),
        plot_size=_number(facts.get("Grundareal")),
        rooms=_whole(facts.get("Rum")),
        bathrooms=_whole(facts.get("Bad")),
        toilets=_whole(facts.get("Toilet")),
        floors=_whole(facts.get("Plan")),
        build_year=_whole(facts.get("Byggeår")),
        energy_label=energy_label(facts.get("Energimærke")),
        covered_parking=_covered_parking(rows),
    )


def _read_economy(page: _ListingPage) -> ListingFields:
    economy = _economy(page.tree, page.text, _LISTING_PAGE)
    return ListingFields(
        price=_number(economy.get("Kontantpris")), owner_cost=_number(economy.get("Ejerudgift"))
    )


def _read_place(page: _ListingPage) -> ListingFields:
    place = _need(page.linked, "Residence", _LISTING_PAGE).get("geo") or {}
    return ListingFields(
        latitude=_coordinate(place.get("latitude")), longitude=_coordinate(place.get("longitude"))
    )


def _read_posted(page: _ListingPage) -> ListingFields:
    posted = _need(page.linked, "RealEstateListing", _LISTING_PAGE).get("datePosted")
    return ListingFields(posted=datetime.fromisoformat(posted).date() if posted else None)


class _Part(NamedTuple):
    """A part of the listing page that can change without the others."""

    name: str
    read: Callable[[_ListingPage], ListingFields]
    facts: tuple[str, ...]


_PARTS = (
    _Part(
        'the table "Boligfakta"',
        _read_home,
        (
            "living_area",
            "plot_size",
            "rooms",
            "bathrooms",
            "toilets",
            "floors",
            "build_year",
            "energy_label",
            "covered_parking",
        ),
    ),
    _Part('the table "Økonomi"', _read_economy, ("price", "owner_cost")),
    _Part('"Residence"', _read_place, ("latitude", "longitude")),
    _Part('"RealEstateListing"', _read_posted, ("posted",)),
)


def _json(text: str, page: str) -> dict[str, Any]:
    try:
        answer = json.loads(text)
    except ValueError as error:
        raise PageChanged(page, "JSON") from error
    if not isinstance(answer, dict):
        raise PageChanged(page, "the outer object")
    return answer


def _need(data: dict[str, Any], key: str, page: str) -> Any:
    value = data.get(key)
    if value is None:
        raise PageChanged(page, f'"{key}"')
    return value


def _economy(tree: LexborHTMLParser, text: str, page: str) -> dict[str, str]:
    """The economy table. It is empty for a home whose page states no economy, which danbolig allows."""
    try:
        economy = dict(_table(tree, "Økonomi", page))
    except PageChanged:
        if _ECONOMY_LABEL.search(text) or _shows_amounts(tree):
            raise
        return {}
    if "Ejerudgift" not in economy and economy.keys() - {"Kontantpris"}:
        # A row that we do not know can be the owner cost under a new name.
        raise PageChanged(page, 'the row "Ejerudgift"')
    return economy


def _shows_amounts(tree: LexborHTMLParser) -> bool:
    """Whether a table, or a section with a table, has an amount in kroner, whatever its label says.

    Prices of similar homes are in a section without tables, so they do not count.
    """
    places = [*tree.css("table"), *tree.css("section:has(table)")]
    return any(_AMOUNT.search(place.text(separator=" ")) for place in places)


def _covered_parking(rows: list[tuple[str, str]]) -> tuple[CoveredParking, ...] | None:
    """Each garage and carport has a row of its own, so a label can occur more than once."""
    found = [
        CoveredParking(kind=_PARKING[label], area=_number(value))
        for label, value in rows
        if label in _PARKING and value.lower() != "nej"
    ]
    return tuple(found) or None


def _table(tree: LexborHTMLParser, title: str, page: str) -> list[tuple[str, str]]:
    """The rows of the fact table with this title, as label and value. A label can occur more than once."""
    for table in tree.css("table"):
        heading = table.css_first("th")
        if heading and heading.text(strip=True) == title:
            rows = [[cell.text(strip=True) for cell in row.css("td")] for row in table.css("tr")]
            return [(row[0], row[1]) for row in rows if len(row) == 2]
    raise PageChanged(page, f'the table "{title}"')


def _linked_data(tree: LexborHTMLParser) -> dict[str, dict[str, Any]]:
    """The first JSON-LD block of each type. A block that we cannot read counts as missing."""
    found: dict[str, dict[str, Any]] = {}
    for script in tree.css('script[type="application/ld+json"]'):
        try:
            block = _json(script.text(), _LISTING_PAGE)
        except PageChanged:
            continue
        kinds = block.get("@type", [])
        for kind in [kinds] if isinstance(kinds, str) else kinds:
            found.setdefault(kind, block)
    return found


def _number(text: str | None) -> Decimal | None:
    """A Danish number, such as "2.195.000 kr." or "129,5 m²". Zero means that nothing is stated."""
    match = re.search(r"\d[\d.]*(?:,\d+)?", text or "")
    return positive(Decimal(match[0].replace(".", "").replace(",", "."))) if match else None


def _whole(text: str | None) -> int | None:
    value = _number(text)
    return int(value) if value is not None else None


def _coordinate(text: str | None) -> float | None:
    return float(text) if text and float(text) else None
