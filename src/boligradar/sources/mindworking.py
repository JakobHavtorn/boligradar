"""The pages of independent agents whose websites run on the same system, from the company Mindworking.

Each page has the data of its home in a script, and the sites use the same names for it. An agent states only
its name and its site.

The parsers take text and return typed values, without network access.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import date
from typing import Any, NamedTuple

from boligradar.model import (
    Address,
    CoveredParking,
    ListingDetails,
    ListingFields,
    ListingRef,
    ListingShop,
    ParkingKind,
    Photo,
    Problem,
)
from boligradar.sources.base import PageChanged, TermsCheck, WrongPage
from boligradar.sources.page_facts import read_facts
from boligradar.sources.photos import photos, smaller
from boligradar.sources.polite import PoliteClient
from boligradar.sources.sitemap import PageClient, Sitemap
from boligradar.sources.values import (
    UNEXPECTED_FORM,
    energy_label,
    floor_in,
    is_same_address,
    json_number,
    json_whole,
    plain_text,
    street_without_village,
    yes_or_no,
)

_LISTING_PAGE = "the listing page"
_DATA = re.compile(r"\bvar caseData\s*=\s*(?=\{)")
_PARKING_AREAS = {"areaGarage": ParkingKind.GARAGE, "areaCarport": ParkingKind.CARPORT}


class MindworkingAgent:
    """Reads the pages of one agent. A subclass names the agent and its site."""

    name: str
    site: str
    # A chain with a single office is its own shop: its pages name no shop, and the general address of the
    # agent counts as the address of the shop.
    is_single_office = False
    terms = TermsCheck(
        checked=date(2026, 12, 27),
        result="No terms for use of the website found, through the links on its pages and in its sitemap. "
        "robots.txt allows the listing pages and the sitemap.",
    )
    reader_version = 2

    def __init__(self, client: PageClient | None = None) -> None:
        self._client: PageClient = client or PoliteClient(self.site)
        link = re.compile(
            rf"{re.escape(self.site)}/[^/?]+/(?P<case>LL\d+|\d{{11}})/"
            r"(?:(?P<street>[^/?]+)-(?P<postcode>\d{4})-)?[^/?]+/?"
        )
        self._sitemap = Sitemap(self._client, "/sitemap.xml", link)

    def read(self, ref: ListingRef) -> ListingDetails | None:
        if ref.seller_listing is None or ref.seller_listing.source != self.name:
            raise ValueError(f"{self.name} has pages for its own homes only")
        case = ref.seller_listing.external_id
        link = self._sitemap.find(case)
        if link is None:
            return None
        return parse_listing(self._client.get(link), link, case, ref.address, type(self))

    def cases_at(self, address: Address) -> list[str]:
        return self._sitemap.cases_at(address)


class LokaltLiebhaveri(MindworkingAgent):
    name = "Lokalt Liebhaveri"
    site = "https://lokaltliebhaveri.dk"
    is_single_office = True


class AndLiving(MindworkingAgent):
    name = "&Living"
    site = "https://andliving.dk"


class Lilienhoff(MindworkingAgent):
    name = "Lilienhoff"
    site = "https://www.lilienhoff.dk"


class BjornByskov(MindworkingAgent):
    name = "Bjørn & Byskov"
    site = "https://bjornbyskov.dk"


class Gravelstone(MindworkingAgent):
    name = "Gravelstone"
    site = "https://www.gravelstone.dk"
    is_single_office = True


class NonboEland(MindworkingAgent):
    name = "Nonbo & Eland"
    site = "https://www.nonbo-eland.dk"


def parse_listing(
    text: str, url: str, case: str, address: Address, agent: type[MindworkingAgent] = MindworkingAgent
) -> ListingDetails:
    """The facts on the page of this case, and the parts of the page that look changed."""
    try:
        page = _Case.of(text)
        is_this_home = page.get("caseNumber") == case and _is_at(page, address)
    except (PageChanged, *UNEXPECTED_FORM) as error:
        raise WrongPage("the page does not say in a known way which home it shows") from error
    if not is_this_home:
        raise WrongPage("the page shows another home")
    facts = _FACTS if agent.is_single_office else _FACTS | {"shop": _shop}
    read, problems = read_facts(page, facts)
    body, pictures, shop = read.pop("text", None), read.pop("photos", ()), read.pop("shop", None)
    is_sold = None
    try:
        is_sold = yes_or_no(page.get("isSold"))
    except (PageChanged, *UNEXPECTED_FORM):
        problems += (Problem(part='"isSold"', facts=()),)
    return ListingDetails(
        fields=ListingFields(**read),
        text=body,
        photos=pictures,
        url=url,
        is_sold=is_sold,
        shop=shop,
        problems=problems,
    )


class _Case(NamedTuple):
    values: dict[str, Any]

    @classmethod
    def of(cls, text: str) -> _Case:
        start = _DATA.search(text)
        if start is None:
            raise PageChanged(_LISTING_PAGE, "the data of the case")
        return cls(json.JSONDecoder().raw_decode(text, start.end())[0])

    def get(self, name: str) -> Any:
        if name not in self.values:
            raise PageChanged(_LISTING_PAGE, f'"{name}"')
        return self.values[name]


def _is_at(page: _Case, address: Address) -> bool:
    return f"{page.get('zipCode'):04}" == address.postcode and is_same_address(_street(page), address.street)


def _street(page: _Case) -> str:
    return street_without_village(page.get("address").strip())


def _covered_parking(page: _Case) -> tuple[CoveredParking, ...] | None:
    """The page has an area for each kind. A zero can also mean that the agent did not fill it in."""
    areas = {kind: json_number(page.get(name)) for name, kind in _PARKING_AREAS.items()}
    return tuple(CoveredParking(kind=kind, area=area) for kind, area in areas.items() if area) or None


def _has_lift(page: _Case) -> bool | None:
    """The page says "Ja", or holds an empty value, which also stands on homes that nobody was asked about."""
    value = page.get("hasElevator")
    if value and value != "Ja":
        raise ValueError("not a known answer")
    return True if value else None


def _photos(page: _Case) -> tuple[Photo, ...]:
    return photos(
        Photo(url=smaller(one["url"]), caption=one["description"] or None, is_floor_plan=is_plan)
        for name, is_plan in (("imagesDefault", False), ("imagesPlan", True))
        for one in page.get(name) or ()
    )


def _coordinate(page: _Case, name: str) -> float | None:
    number = json_number(page.get(name))
    return None if number is None else float(number)


def _posted(page: _Case) -> date | None:
    posted = page.get("firstListingDate")
    return date.fromisoformat(posted) if posted else None


def _shop(page: _Case) -> ListingShop:
    """The department that handles the sale, by its number on the chain's site."""
    return ListingShop(number=str(page.get("departmentId")))


def _text(page: _Case) -> str | None:
    parts = (plain_text(page.get(name)) for name in ("websiteHeadline", "descriptionHtml"))
    return "\n\n".join(part for part in parts if part) or None


# How to read each listing field, the text and the photos.
_FACTS: dict[str, Callable[[_Case], object]] = {
    "price": lambda page: json_number(page.get("priceSale")),
    "owner_cost": lambda page: json_number(page.get("ownerSpendingPerMonth")),
    "living_area": lambda page: json_number(page.get("areaLiving")),
    "plot_size": lambda page: json_number(page.get("areaGround")),
    "rooms": lambda page: json_whole(page.get("rooms")),
    "bathrooms": lambda page: json_whole(page.get("roomsBath")),
    "toilets": lambda page: json_whole(page.get("roomsToilet")),
    "floors": lambda page: json_whole(page.get("floors")),
    "floor": lambda page: floor_in(_street(page)),
    "has_lift": _has_lift,
    "build_year": lambda page: json_whole(page.get("yearBuilt")),
    "rebuilt_year": lambda page: json_whole(page.get("yearRebuilt")),
    "energy_label": lambda page: energy_label(page.get("energyMark")),
    "latitude": lambda page: _coordinate(page, "latitude"),
    "longitude": lambda page: _coordinate(page, "longitude"),
    "posted": _posted,
    "covered_parking": _covered_parking,
    "text": _text,
    "photos": _photos,
}
