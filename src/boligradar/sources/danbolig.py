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

from selectolax.lexbor import LexborHTMLParser, LexborNode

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
    ListingShop,
    ParkingKind,
    Photo,
    Problem,
    ShopFacts,
    Status,
    UnreadableEntry,
)
from boligradar.sources.base import PageChanged, SourceError, TermsCheck, WrongPage
from boligradar.sources.case_numbers import chain_of, seller_listing
from boligradar.sources.photos import photos, smaller
from boligradar.sources.polite import PoliteClient
from boligradar.sources.values import (
    UNEXPECTED_FORM,
    danish_number,
    energy_label,
    floor_in,
    floor_number,
    linked_data,
    plain_text,
    positive,
    shop_facts,
)

SITE = "https://danbolig.dk"
_SEARCH = "/api/v1/properties/list"
_FILTERS = {AreaKind.POSTCODE: "ZipcodeString", AreaKind.MUNICIPALITY: "District"}
_HOME_TYPES = {
    "Villa": HomeType.HOUSE,
    "Rækkehus": HomeType.TERRACED_HOUSE,
    "Lejlighed": HomeType.APARTMENT,
    "Villalejlighed": HomeType.APARTMENT,
    "Fritidsbolig": HomeType.HOLIDAY_HOME,
    "Andelsbolig": HomeType.COOPERATIVE_HOME,
    "Helårsgrund": HomeType.PLOT,
    "Fritidsgrund": HomeType.PLOT,
}
_COOPERATIVE = "Andelsbolig"
_ALL_YEAR_PLOT, _HOLIDAY_PLOT = "Helårsgrund", "Fritidsgrund"
_PARKING = {"Garage": ParkingKind.GARAGE, "Carport": ParkingKind.CARPORT}
_ECONOMY_LABEL = re.compile(r">\s*(Kontantpris|Købspris|Ejerudgift|Ydelse)\s*:?\s*<")
_AMOUNT = re.compile(r"\d\s*(kr|DKK)\b|\b(kr\.?|DKK)\s*\d", re.IGNORECASE)
# The page of a cooperative home has other names for the price and for the monthly fee ("Ydelse").
_PRICE_ROWS = {"Kontantpris", "Købspris", "Teknisk Pris"}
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

    reader_version = 4  # 4: the photos of the gallery in the linked data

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

    def read(self, ref: ListingRef) -> ListingDetails | None:
        if ref.seller_listing is None or ref.seller_listing.source != self.name:
            raise ValueError("danbolig has pages for its own homes only")
        # Another index can show the home too. Its number alone does not lead to the page.
        link = ref.url if ref.own else ref.seller_url
        return parse_listing(self._client.get(link), link) if link else None

    def read_shop(self, link: str) -> ShopFacts:
        """The name and the address of the shop on its page on the chain's site."""
        return shop_facts(LexborHTMLParser(self._client.get(link)))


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
    """One home of the result list. None when it is for rent, or its type is not one of ours."""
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
    # A combined type, such as "Villa / Fritidsbolig", counts as its first part. But a home that is also a
    # cooperative home is one, because its price and its costs mean something else.
    kinds = [kind.strip() for kind in _need(home, "type", page).split("/")]
    kind = _COOPERATIVE if _COOPERATIVE in kinds else kinds[0]
    home_type = _HOME_TYPES.get(kind)
    if home_type is None:
        return None
    facts = {fact["name"]: html.unescape(fact["value"]) for fact in _need(home, "factsDesktop", page)}
    if "MonthlyPayment" in facts and "Price" not in facts:
        return None  # It is for rent.
    case = _need(home, "propertyId", page)
    is_own = _need(home, "isDanbolig", page)
    external_id = _external_id(home, page)
    url = _need(home, "url", page)
    street = _need(home, "address", page).strip()
    return ListingRef(
        source=Danbolig.name,
        external_id=external_id,
        case_number=case,
        url=SITE + url if url.startswith("/") else url,
        seller_listing=ListingId(source=Danbolig.name, external_id=external_id)
        if is_own
        else seller_listing(case),
        agent=Danbolig.name if is_own else chain_of(case),
        address=Address(
            street=street,
            postcode=f"{_need(home, 'zipCode', page):04}",
            city=_need(home, "city", page),
        ),
        home_type=home_type,
        status=Status.SOLD if _need(home, "isSold", page) else Status.FOR_SALE,
        fields=ListingFields(
            price=positive(Decimal(f"{_need(home, 'price', page):.0f}")),
            living_area=danish_number(facts.get("LivingAreaM2")),
            plot_size=danish_number(facts.get("GroundAreaM2")),
            rooms=_whole(facts.get("Rooms")),
            energy_label=energy_label(facts.get("EnergyLabel")),
            floor=floor_in(street) if home_type.is_shared else None,
            is_for_all_year={_ALL_YEAR_PLOT: True, _HOLIDAY_PLOT: False}.get(kind),
        ),
    )


def parse_listing(text: str, url: str) -> ListingDetails:
    """The facts on the page of the listing with this link, and the parts of the page that look changed."""
    tree = LexborHTMLParser(text)
    page = _ListingPage(text, tree, linked_data(tree))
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
    pictures: tuple[Photo, ...] = ()
    try:
        pictures = _photos(page)
    except UNEXPECTED_FORM:
        problems.append(Problem(part="the photos", facts=("photos",)))
    else:
        # A listing always has photos. Without one, the page keeps them in a place that we do not know.
        if not any(not one.is_floor_plan for one in pictures):
            problems.append(Problem(part="the photos", facts=("photos",)))
    if "product" not in page.linked:
        problems.append(Problem(part='"product"', facts=("text",)))
    description = page.linked.get("product", {}).get("description")
    shop, problems = _read_shop(page, problems)
    return ListingDetails(
        fields=fields,
        text=plain_text(description),
        photos=pictures,
        shop=shop,
        problems=tuple(problems),
    )


def _read_shop(page: _ListingPage, problems: list[Problem]) -> tuple[ListingShop | None, list[Problem]]:
    """The shop that handles the sale. A broken card costs only this fact."""
    try:
        return _shop(page), problems
    except PageChanged as error:
        problems.append(Problem(part=error.missing, facts=("shop",)))
    except UNEXPECTED_FORM:
        problems.append(Problem(part="the card of the shop", facts=("shop",)))
    return None, problems


def _shop(page: _ListingPage) -> ListingShop:
    """The shop from the data of the employee card on the page, which also names its number and name."""
    card = page.tree.css_first("o-employee-card")
    employee = json.loads(card.attributes.get(":employee") or "null") if card else None
    if not isinstance(employee, dict):
        raise PageChanged(_LISTING_PAGE, "the card of the shop")
    try:
        number, slug, name = (str(employee[key]) for key in ("brokerId", "url", "brokerName"))
    except KeyError as error:
        raise PageChanged(_LISTING_PAGE, f"the data of the shop: {error}") from error
    if not slug.strip("/"):
        raise PageChanged(_LISTING_PAGE, "the link of the shop")
    return ListingShop(number=number, link=f"{SITE}/ejendomsmaegler/{slug.strip('/')}/", name=name or None)


def _photos(page: _ListingPage) -> tuple[Photo, ...]:
    """The photos of the home, and then its floor plans.

    The attributes of some elements hold JSON. Since December 2026, the photos are in the gallery of the
    linked data instead, without captions, and the attribute `:images` is empty.
    """
    beside_text = _described(page.tree, "o-property-details", ":images", is_plan=False)
    in_gallery = [
        Photo(url=_sized(one["contentUrl"]), caption=None, is_floor_plan=False)
        for one in page.linked.get("ImageGallery", {}).get("associatedMedia", [])
    ]
    plans = _described(page.tree, "o-property-floorplan", ":floorplan2d", is_plan=True)
    return photos([*(beside_text or in_gallery), *plans])


def _described(tree: LexborHTMLParser, selector: str, name: str, *, is_plan: bool) -> list[Photo]:
    """The pictures in the JSON of an attribute, each with its caption."""
    return [
        Photo(url=_sized(one["url"]), caption=one["description"] or None, is_floor_plan=is_plan)
        for element in tree.css(selector)
        for one in json.loads(element.attributes.get(name) or "[]")
    ]


def _sized(url: str) -> str:
    """The address of a copy that is large enough for us."""
    return f"{url}&width=1200" if url.startswith("https://cdn.danbolig.dk/") else smaller(url)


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
        living_area=danish_number(facts.get("Boligareal")),
        plot_size=danish_number(facts.get("Grundareal")),
        rooms=_whole(facts.get("Rum")),
        bathrooms=_whole(facts.get("Bad")),
        toilets=_whole(facts.get("Toilet")),
        floors=_whole(facts.get("Plan")),
        floor=floor_number(facts.get("Etage")),
        has_lift=_has_lift(page.tree),
        build_year=_whole(facts.get("Byggeår")),
        rebuilt_year=_whole(facts.get("Ombygget")),
        energy_label=energy_label(facts.get("Energimærke")),
        covered_parking=_covered_parking(rows),
    )


def _has_lift(tree: LexborHTMLParser) -> bool | None:
    """The table "Faciliteter" names what a home has. What it leaves out is unknown, and not a "no"."""
    table = _find_table(tree, "Faciliteter")
    names = [name.text(strip=True) for name in table.css("li")] if table else []
    return True if "Elevator" in names else None


def _read_economy(page: _ListingPage) -> ListingFields:
    economy = _economy(page.tree, page.text, _LISTING_PAGE)
    return ListingFields(
        price=danish_number(economy.get("Kontantpris") or economy.get("Købspris")),
        technical_price=danish_number(economy.get("Teknisk Pris")),
        owner_cost=danish_number(economy.get("Ejerudgift") or economy.get("Ydelse")),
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
            "floor",
            "has_lift",
            "build_year",
            "rebuilt_year",
            "energy_label",
            "covered_parking",
        ),
    ),
    _Part('the table "Økonomi"', _read_economy, ("price", "technical_price", "owner_cost")),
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
    if not economy.keys() & {"Ejerudgift", "Ydelse"} and economy.keys() - _PRICE_ROWS:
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
        CoveredParking(kind=_PARKING[label], area=danish_number(value))
        for label, value in rows
        if label in _PARKING and value.lower() != "nej"
    ]
    return tuple(found) or None


def _table(tree: LexborHTMLParser, title: str, page: str) -> list[tuple[str, str]]:
    """The rows of the fact table with this title, as label and value. A label can occur more than once."""
    table = _find_table(tree, title)
    if table is None:
        raise PageChanged(page, f'the table "{title}"')
    rows = [[cell.text(strip=True) for cell in row.css("td")] for row in table.css("tr")]
    return [(row[0], row[1]) for row in rows if len(row) == 2]


def _find_table(tree: LexborHTMLParser, title: str) -> LexborNode | None:
    for table in tree.css("table"):
        heading = table.css_first("th")
        if heading and heading.text(strip=True) == title:
            return table
    return None


def _whole(text: str | None) -> int | None:
    value = danish_number(text)
    return int(value) if value is not None else None


def _coordinate(text: str | None) -> float | None:
    return float(text) if text and float(text) else None
