"""RealMæglerne: the pages of the homes that the chain RealMæglerne sells.

The sitemap has no homes. The link of a page is the case number and the address, so we make it ourselves.
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import NamedTuple

from selectolax.lexbor import LexborHTMLParser, LexborNode

from boligradar.model import (
    Address,
    CoveredParking,
    ListingDetails,
    ListingFields,
    ListingRef,
    ListingShop,
    ParkingKind,
    Photo,
    ShopFacts,
)
from boligradar.sources.base import PageChanged, PageMissing, TermsCheck, WrongPage
from boligradar.sources.page_facts import read_facts
from boligradar.sources.photos import photos, realequity_photo
from boligradar.sources.polite import PoliteClient
from boligradar.sources.sitemap import PageClient
from boligradar.sources.values import (
    UNEXPECTED_FORM,
    danish_number,
    energy_label,
    floor_in,
    is_same_address,
    link_form,
    linked_data,
    plain_text,
    shop_facts,
    stated_number,
    stated_whole,
    street_without_village,
)

SITE = "https://www.realmaeglerne.dk"
_LISTING_PAGE = "RealMæglerne's listing page"
_YEARS = re.compile(r"(\d{4})?\s*(?:/\s*(\d{4})?)?")
_PLANS = ".blueprint-content"
_PARKING_WORDS = {"garage": ParkingKind.GARAGE, "carport": ParkingKind.CARPORT}


class RealMaeglerne:
    name = "RealMæglerne"
    terms = TermsCheck(
        checked=date(2026, 12, 27),
        result="No terms for use of the website found, through the links on its front page. "
        "robots.txt allows everything except PDF files.",
    )
    reader_version = 2

    def __init__(self, client: PageClient | None = None) -> None:
        self._client: PageClient = client or PoliteClient(SITE)

    def read(self, ref: ListingRef) -> ListingDetails | None:
        if ref.seller_listing is None or ref.seller_listing.source != self.name:
            raise ValueError("RealMæglerne has pages for its own homes only")
        case = ref.seller_listing.external_id
        link = f"{SITE}/bolig/{case}-{link_form(ref.address.street)}"
        try:
            page = self._client.get(link)
        except PageMissing:
            return None
        return parse_listing(page, link, case, ref.address)

    def read_shop(self, link: str) -> ShopFacts:
        """The name and the address of the shop on its page on the chain's site."""
        return shop_facts(LexborHTMLParser(self._client.get(link)))


def parse_listing(text: str, url: str, case: str, address: Address) -> ListingDetails:
    """The facts on the page of this case, and the parts of the page that look changed."""
    page = _Page(LexborHTMLParser(text))
    try:
        is_this_home = _is_same_case(page.fact("Sagsnummer"), case) and _is_at(page, address)
    except (PageChanged, *UNEXPECTED_FORM) as error:
        raise WrongPage("RealMæglerne's page does not say in a known way which home it shows") from error
    if not is_this_home:
        raise WrongPage("RealMæglerne's page shows another home")
    read, problems = read_facts(page, _FACTS)
    body, pictures, shop = read.pop("text", None), read.pop("photos", ()), read.pop("shop", None)
    return ListingDetails(
        fields=ListingFields(**read),
        text=body,
        photos=pictures,
        url=url,
        shop=shop,
        problems=problems,
    )


class _Page(NamedTuple):
    tree: LexborHTMLParser

    def rows(self, table: str) -> dict[str, LexborNode]:
        """The value beside each label in a table."""
        rows = {}
        for row in self.tree.css(f"{table} .table-item"):
            cells = [cell for cell in row.iter() if cell.tag == "div"]
            if len(cells) == 2:
                rows[cells[0].text(strip=True)] = cells[1]
        return rows

    def fact(self, label: str) -> str | None:
        """A value in the table of facts. None when the page leaves the row out."""
        facts = self.rows(".js-table-wrapper")
        if "Sagsnummer" not in facts:
            raise PageChanged(_LISTING_PAGE, "the table of facts")
        return facts[label].text(strip=True) if label in facts else None

    def cost(self, label: str) -> str:
        """A value in the table of costs, which is the table with the down payment."""
        costs = self.rows(".table-wrapper:not(.js-table-wrapper)")
        if label not in costs:
            raise PageChanged(_LISTING_PAGE, f'the row "{label}"')
        return costs[label].text(strip=True)


def _is_same_case(stated: str | None, case: str) -> bool:
    """Whether the page names this case. The page and the index may differ in the hyphen after the office."""
    return stated is not None and stated.replace("-", "") == case.replace("-", "")


def _is_at(page: _Page, address: Address) -> bool:
    stated = linked_data(page.tree)["Residence"]["address"]
    return bool(stated["postalCode"] == address.postcode) and is_same_address(_street(page), address.street)


def _street(page: _Page) -> str:
    """The street, floor and door. For a house the page has "Prøvevej 7, "."""
    stated = linked_data(page.tree)["Residence"]["address"]["streetAddress"]
    return street_without_village(stated.strip(", "))


def _years(page: _Page) -> tuple[int | None, int | None]:
    """The build year and the year of rebuilding, from a value such as "1928 / 1935"."""
    match = _YEARS.fullmatch(page.fact("Bygget/ombygget") or "")
    if match is None:
        raise ValueError("not one or two years")
    built, rebuilt = (int(year or 0) or None for year in match.groups())
    return built, rebuilt


def _energy_label(page: _Page) -> str | None:
    label = page.tree.css_first(".js-table-wrapper [data-energylabel]")
    return energy_label(label.attributes.get("data-energylabel")) if label is not None else None


def _covered_parking(page: _Page) -> tuple[CoveredParking, ...] | None:
    """The rows "Garage" and "Carport". One row can hold both: "Garage/Carport" with "19/16 m²"."""
    found = []
    for label, value in page.rows(".js-table-wrapper").items():
        kinds = [_PARKING_WORDS.get(word) for word in label.casefold().split("/")]
        areas: list[Decimal | None] = [danish_number(part) for part in value.text().split("/")]
        if len(areas) != len(kinds):
            areas = [None] * len(kinds)
        found += [
            CoveredParking(kind=kind, area=area) for kind, area in zip(kinds, areas, strict=True) if kind
        ]
    return tuple(found) or None


def _photos(page: _Page) -> tuple[Photo, ...]:
    """The window with the photos has a part for the plans. A page without that window has no photos."""
    return photos(
        Photo(url=realequity_photo(image.attributes["data-src"] or ""), is_floor_plan=is_plan)
        for part, is_plan in (
            (".images-content .image-gallery:not(.large-images)", False),
            (".blueprint-content", True),
        )
        for image in page.tree.css(f"{part} img[data-src]")
    )


def _text(page: _Page) -> str | None:
    body = page.tree.css_first(".text-wrapper .text-full")
    if body is None:
        raise PageChanged(_LISTING_PAGE, "the text")
    return plain_text(body.html)


def _shop(page: _Page) -> ListingShop:
    """The shop from the page's own broker data, which also links the shop's page in the header."""
    number = page.tree.css_first("span.js-butikId")
    named = page.tree.css_first("input.js-choose-broker-name-val")
    link = page.tree.css_first(".header__title a")
    href = (link.attributes.get("href") if link else None) or ""
    if number is None or named is None or not re.fullmatch(r"/?\w+/", href):
        raise PageChanged(_LISTING_PAGE, "the shop of the listing")
    return ListingShop(
        number=number.text(strip=True),
        link=href,
        name=html.unescape(named.attributes.get("value") or "") or None,
    )


# How to read each listing field, the text and the photos. The page states no bathrooms, toilets, coordinates
# or date, and we have not seen how it marks a home that is sold.
_FACTS: dict[str, Callable[[_Page], object]] = {
    "price": lambda page: stated_number(page.cost("Kontantpris")),
    "owner_cost": lambda page: stated_number(page.cost("Ejerudgift")),
    "living_area": lambda page: stated_number(page.fact("Boligareal")),
    "plot_size": lambda page: stated_number(page.fact("Grundareal")),
    "rooms": lambda page: stated_whole(page.fact("Antal rum")),
    "floors": lambda page: stated_whole(page.fact("Etager")),
    "floor": lambda page: floor_in(_street(page)),
    "build_year": lambda page: _years(page)[0],
    "rebuilt_year": lambda page: _years(page)[1],
    "energy_label": _energy_label,
    "covered_parking": _covered_parking,
    "shop": _shop,
    "text": _text,
    "photos": _photos,
}
