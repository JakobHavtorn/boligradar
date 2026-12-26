"""danbolig: an index of homes from many agents, and details for the homes it sells itself.

The parsers take text and return typed values, without network access.
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Iterator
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
    ListingRef,
    ParkingKind,
    Status,
)
from boligradar.sources.base import PageChanged, SourceError, TermsCheck
from boligradar.sources.polite import PoliteClient

SITE = "https://danbolig.dk"
_SEARCH = "/api/v1/properties/list"
_FILTERS = {AreaKind.POSTCODE: "ZipcodeString", AreaKind.MUNICIPALITY: "District"}
_HOME_TYPES = {"Villa": HomeType.HOUSE, "Rækkehus": HomeType.TERRACED_HOUSE}
_PARKING = {"Garage": ParkingKind.GARAGE, "Carport": ParkingKind.CARPORT}
# The end of another agent's case number names its chain. Only endings that we have seen are here.
_AGENTS = {"hom": "home", "est": "Estate", "nyb": "Nybolig"}
_ECONOMY_LABEL = re.compile(r">\s*(Kontantpris|Ejerudgift)\s*:?\s*<")
_AMOUNT = re.compile(r"\d\s*(kr|DKK)\b|\b(kr\.?|DKK)\s*\d", re.IGNORECASE)
_ENERGY_LABEL = re.compile(r"[A-G](\d{4})?")
# Homes can appear or disappear while we read the pages, so a few may be missing from the total.
_TOLERATED_LOSS = 0.05


class SearchPage(NamedTuple):
    total: int  # how many homes of any type the whole search has
    shown: int  # how many homes of any type this page has
    homes: list[ListingRef]  # the homes on this page whose type we know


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

    def __init__(self, client: Client | None = None) -> None:
        self._client: Client = client or PoliteClient(SITE)

    def search(self, area: Area, home_types: set[HomeType]) -> Iterator[ListingRef]:
        seen = 0
        number = 1
        while True:
            body = {
                "filters": [{"key": _FILTERS[area.kind], "value": area.code}],
                "orderBy": "relevant",
                "page": number,
            }
            page = parse_search(self._client.post(_SEARCH, body))
            yield from (home for home in page.homes if home.home_type in home_types)
            seen += page.shown
            if seen >= page.total:
                return
            if page.shown == 0:
                if page.total - seen > max(2, page.total * _TOLERATED_LOSS):
                    raise SourceError(f"danbolig announced {page.total} homes in {area}, but showed {seen}")
                return
            number += 1

    def fetch(self, ref: ListingRef) -> ListingDetails:
        if not ref.own:
            raise ValueError("only danbolig's own listings have a page there")
        return parse_listing(self._client.get(ref.url))


def parse_search(text: str) -> SearchPage:
    page = "danbolig's search result"
    answer = _json(text, page)
    total = _need(answer, "totalCount", page)
    if total == 0:
        return SearchPage(0, 0, [])
    items = _need(answer, "data", page)
    homes = [_need(item, "data", page) for item in items if item.get("responseType") == "property"]
    known = [_listing_ref(home, page) for home in homes]
    return SearchPage(total, len(homes), [home for home in known if home])


def _listing_ref(home: dict[str, Any], page: str) -> ListingRef | None:
    # A combined type, such as "Villa / Fritidsbolig", counts as its first part.
    home_type = _HOME_TYPES.get(_need(home, "type", page).split("/")[0].strip())
    if home_type is None:
        return None
    facts = {fact["name"]: html.unescape(fact["value"]) for fact in _need(home, "factsDesktop", page)}
    own = _need(home, "isDanbolig", page)
    url = _need(home, "url", page)
    case = _need(home, "propertyId", page)
    return ListingRef(
        source=Danbolig.name,
        external_id=f"{case}-{_need(home, 'brokerId', page)}",
        url=SITE + url if url.startswith("/") else url,
        own=own,
        agent="danbolig" if own else _AGENTS.get(case[-3:]),
        address=Address(
            street=_need(home, "address", page).strip(),
            postcode=f"{_need(home, 'zipCode', page):04}",
            city=_need(home, "city", page),
        ),
        home_type=home_type,
        status=Status.SOLD if _need(home, "isSold", page) else Status.FOR_SALE,
        fields=ListingFields(
            price=_positive(Decimal(f"{_need(home, 'price', page):.0f}")),
            living_area=_number(facts.get("LivingAreaM2")),
            plot_size=_number(facts.get("GroundAreaM2")),
            rooms=_whole(facts.get("Rooms")),
            energy_label=_energy_label(facts.get("EnergyLabel")),
        ),
    )


def parse_listing(text: str) -> ListingDetails:
    page = "danbolig's listing page"
    tree = LexborHTMLParser(text)
    rows = _table(tree, "Boligfakta", page)
    facts = dict(rows)
    economy = _economy(tree, text, page)
    linked = _linked_data(tree, page)
    place = _need(linked, "Residence", page).get("geo", {})
    posted = _need(linked, "RealEstateListing", page).get("datePosted")
    return ListingDetails(
        text=_plain_text(linked.get("product", {}).get("description")),
        fields=ListingFields(
            price=_number(economy.get("Kontantpris")),
            owner_cost=_number(economy.get("Ejerudgift")),
            living_area=_number(facts.get("Boligareal")),
            plot_size=_number(facts.get("Grundareal")),
            rooms=_whole(facts.get("Rum")),
            bathrooms=_whole(facts.get("Bad")),
            toilets=_whole(facts.get("Toilet")),
            floors=_whole(facts.get("Plan")),
            build_year=_whole(facts.get("Byggeår")),
            energy_label=_energy_label(facts.get("Energimærke")),
            covered_parking=_covered_parking(rows),
            latitude=_coordinate(place.get("latitude")),
            longitude=_coordinate(place.get("longitude")),
            posted=datetime.fromisoformat(posted).date() if posted else None,
        ),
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


def _linked_data(tree: LexborHTMLParser, page: str) -> dict[str, dict[str, Any]]:
    """The first JSON-LD block of each type."""
    found: dict[str, dict[str, Any]] = {}
    for script in tree.css('script[type="application/ld+json"]'):
        block = _json(script.text(), page)
        kinds = block.get("@type", [])
        for kind in [kinds] if isinstance(kinds, str) else kinds:
            found.setdefault(kind, block)
    return found


def _plain_text(source: str | None) -> str | None:
    if not source:
        return None
    with_lines = re.sub(r"<br\s*/?>|</p>", "\n", source)
    text = LexborHTMLParser(with_lines).text().replace("\xa0", " ")
    return re.sub(r"\n{3,}", "\n\n", text).strip() or None


def _number(text: str | None) -> Decimal | None:
    """A Danish number, such as "2.195.000 kr." or "129,5 m²". Zero means that nothing is stated."""
    match = re.search(r"\d[\d.]*(?:,\d+)?", text or "")
    return _positive(Decimal(match[0].replace(".", "").replace(",", "."))) if match else None


def _positive(value: Decimal) -> Decimal | None:
    return value if value > 0 else None


def _whole(text: str | None) -> int | None:
    value = _number(text)
    return int(value) if value is not None else None


def _energy_label(text: str | None) -> str | None:
    label = (text or "").strip().upper()
    return label if _ENERGY_LABEL.fullmatch(label) else None


def _coordinate(text: str | None) -> float | None:
    return float(text) if text and float(text) else None
