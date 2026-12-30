"""Byens Bolig: the pages of the homes that this agent in Copenhagen sells.

Its links do not have the case number that the indexes show, so we find its homes by address.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date
from typing import Any, NamedTuple

from selectolax.lexbor import LexborHTMLParser

from boligradar.model import (
    Address,
    CoveredParking,
    ListingDetails,
    ListingFields,
    ListingRef,
    ParkingKind,
    Photo,
    Problem,
)
from boligradar.sources.base import PageChanged, TermsCheck, WrongPage
from boligradar.sources.nextjs import NextData, next_data
from boligradar.sources.page_facts import read_facts
from boligradar.sources.photos import photos, realequity_photo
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
    stated_email,
    street_without_village,
    yes_or_no,
)

SITE = "https://www.byens-bolig.dk"
_CASE_LINK = re.compile(
    rf"{re.escape(SITE)}/ejendom/"
    r"(?:(?P<street>[^/?]+?)--(?P<postcode>\d{4})-)?[^/?]+____(?P<case>[0-9a-f-]{36})/?"
)
_LISTING_PAGE = "Byens Bolig's listing page"
_PARKING_AREAS = {"garageArea": ParkingKind.GARAGE, "carportArea": ParkingKind.CARPORT}


class ByensBolig:
    name = "Byens Bolig"
    terms = TermsCheck(
        checked=date(2026, 12, 27),
        result="No terms for use of the website found, through the links on its front page. "
        "robots.txt allows the listing pages and the sitemap.",
    )
    reader_version = 2

    def __init__(self, client: PageClient | None = None) -> None:
        self._client: PageClient = client or PoliteClient(SITE)
        self._sitemap = Sitemap(self._client, "/sitemap.xml", _CASE_LINK)

    def read(self, ref: ListingRef) -> ListingDetails | None:
        if ref.seller_listing is None or ref.seller_listing.source != self.name:
            raise ValueError("Byens Bolig has pages for its own homes only")
        case = ref.seller_listing.external_id
        link = self._sitemap.find(case)
        return parse_listing(self._client.get(link), link, case, ref.address) if link else None

    def cases_at(self, address: Address) -> list[str]:
        return self._sitemap.cases_at(address)


def parse_listing(text: str, url: str, case: str, address: Address) -> ListingDetails:
    """The facts on the page of this case, and the parts of the page that look changed."""
    try:
        page = _Case.of(text, case)
        is_this_home = _is_at(page, address)
    except (PageChanged, *UNEXPECTED_FORM) as error:
        raise WrongPage("Byens Bolig's page does not say in a known way which home it shows") from error
    if not is_this_home:
        raise WrongPage("Byens Bolig's page shows another home")
    read, problems = read_facts(page, _FACTS)
    body, pictures, is_sold = read.pop("text", None), read.pop("photos", ()), None
    try:
        is_sold = yes_or_no(page.get("isSold"))
    except (PageChanged, *UNEXPECTED_FORM):
        problems += (Problem(part='"isSold"', facts=()),)
    return ListingDetails(
        email=stated_email(text),
        fields=ListingFields(**read),
        text=body,
        photos=pictures,
        url=url,
        is_sold=is_sold,
        problems=problems,
    )


class _Case(NamedTuple):
    values: dict[str, Any]
    data: NextData

    @classmethod
    def of(cls, text: str, case: str) -> _Case:
        data = next_data(LexborHTMLParser(text))
        for one in data.objects():
            # The page also has a short form of similar homes, and none of them has this id.
            if one.get("id") == case and "caseNumber" in one:
                return cls(one, data)
        raise PageChanged(_LISTING_PAGE, "the data of the case")

    def get(self, name: str) -> Any:
        if name not in self.values:
            raise PageChanged(_LISTING_PAGE, f'"{name}"')
        value = self.values[name]
        return self.data.text(value) if isinstance(value, str) else value


def _is_at(page: _Case, address: Address) -> bool:
    postcode = page.get("zipAndCity").split()[0]
    return bool(postcode == address.postcode) and is_same_address(_street(page), address.street)


def _street(page: _Case) -> str:
    """The street, floor and door. For a house the page has "Prøvevej 7, "."""
    return street_without_village(page.get("shortAddress").strip(", "))


def _covered_parking(page: _Case) -> tuple[CoveredParking, ...] | None:
    areas = {kind: json_number(page.get(name)) for name, kind in _PARKING_AREAS.items()}
    return tuple(CoveredParking(kind=kind, area=area) for kind, area in areas.items() if area) or None


def _photos(page: _Case) -> tuple[Photo, ...]:
    return photos(
        Photo(
            url=realequity_photo(one["lgUrl"]),
            caption=one["description"] or None,
            is_floor_plan=one["namespace"].endswith(".drawing"),
        )
        for one in page.get("images") or ()
        if not one["aiMarking"]
    )


def _coordinate(page: _Case, name: str) -> float | None:
    number = json_number(page.get(name))
    return None if number is None else float(number)


def _text(page: _Case) -> str | None:
    texts = page.get("marketingTexts")
    parts = (plain_text(page.data.text(texts[name])) for name in ("headline", "description"))
    return "\n\n".join(part for part in parts if part) or None


# How to read each listing field, the text and the photos. The page does not state bathrooms, toilets or a
# date.
_FACTS: dict[str, Callable[[_Case], object]] = {
    "price": lambda page: json_number(page.get("price")),
    "owner_cost": lambda page: json_number(page.get("ownerExpensesTotalMonthly")),
    "living_area": lambda page: json_number(page.get("housingArea")),
    "plot_size": lambda page: json_number(page.get("plotArea")),
    "rooms": lambda page: json_whole(page.get("numberOfRooms")),
    "floors": lambda page: json_whole(page.get("noOfStories")),
    "floor": lambda page: floor_in(_street(page)),
    "build_year": lambda page: json_whole(page.get("yearBuilt")),
    "rebuilt_year": lambda page: json_whole(page.get("yearRenovationAddition")),
    "energy_label": lambda page: energy_label(page.get("energyLabel")),
    "latitude": lambda page: _coordinate(page, "latitude"),
    "longitude": lambda page: _coordinate(page, "longitude"),
    "covered_parking": _covered_parking,
    "text": _text,
    "photos": _photos,
}
