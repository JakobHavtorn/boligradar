"""EDC: the pages of the homes that the chain EDC sells.

The parsers take text and return typed values, without network access.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, NamedTuple

from selectolax.lexbor import LexborHTMLParser

from boligradar.model import (
    Address,
    ListingDetails,
    ListingFields,
    ListingRef,
    ListingShop,
    Photo,
    Problem,
    ShopFacts,
)
from boligradar.sources.base import PageChanged, TermsCheck, WrongPage
from boligradar.sources.nextjs import NextData, next_data, objects_in
from boligradar.sources.page_facts import read_facts
from boligradar.sources.photos import photos
from boligradar.sources.polite import PoliteClient
from boligradar.sources.sitemap import PageClient, Sitemap
from boligradar.sources.values import (
    UNEXPECTED_FORM,
    energy_label,
    first_block,
    floor_in,
    is_same_address,
    json_number,
    plain_text,
    stated_number,
    stated_whole,
    street_without_village,
    yes_or_no,
)

SITE = "https://www.edc.dk"
# One file has the cases of all home types.
_SITEMAP = "/sitemap-cases-1.xml"
_CASE_LINK = re.compile(rf"{re.escape(SITE)}/alle-boliger/[^?]*/(?P<case>\d{{8}})/?")
_LISTING_PAGE = "EDC's listing page"


class Edc:
    name = "EDC"
    terms = TermsCheck(
        checked=date(2026, 12, 27),
        result="The terms allow downloads for personal, non-commercial use. They prohibit text and data "
        "mining and automated analysis, and require a written agreement for use of the data by others. "
        f"They stand at {SITE}/om-edc/politikker/ansvarsfraskrivelse/. "
        "robots.txt allows the listing pages and the sitemaps.",
    )
    reader_version = 2

    def __init__(self, client: PageClient | None = None, today: Callable[[], date] = date.today) -> None:
        self._client: PageClient = client or PoliteClient(SITE)
        self._today = today
        self._sitemap = Sitemap(self._client, _SITEMAP, _CASE_LINK)

    def read(self, ref: ListingRef) -> ListingDetails | None:
        if ref.seller_listing is None or ref.seller_listing.source != self.name:
            raise ValueError("EDC has pages for its own homes only")
        case = ref.seller_listing.external_id
        link = self._sitemap.find(case)
        if link is None:
            return None
        return parse_listing(self._client.get(link), link, case, ref.address, self._today())

    def read_shop(self, link: str) -> ShopFacts:
        """The name and the address of the shop on its page on the chain's site."""
        return shop_page_facts(self._client.get(link))


def parse_listing(text: str, url: str, case: str, address: Address, read_on: date) -> ListingDetails:
    """The facts on the page of this case, and the parts of the page that look changed.

    The page states how many days the home has been for sale, so `read_on` gives the posting date.
    """
    page = _Page.of(text, case, read_on)
    if not page.is_at(address):
        raise WrongPage("EDC's page shows another home")
    read, problems = read_facts(page, _FACTS)
    body, pictures = read.pop("text", None), read.pop("photos", ())
    is_sold = None
    try:
        is_sold = yes_or_no(page.value("isSold"))
    except (PageChanged, *UNEXPECTED_FORM):
        problems += (Problem(part='"isSold"', facts=()),)
    shop, problems = _read_shop(text, problems)
    return ListingDetails(
        fields=ListingFields(**read),
        text=body,
        photos=pictures,
        url=url,
        is_sold=is_sold,
        shop=shop,
        problems=problems,
    )


def _read_shop(text: str, problems: tuple[Problem, ...]) -> tuple[ListingShop | None, tuple[Problem, ...]]:
    """The shop that handles the sale. A broken part costs only this fact."""
    try:
        return _shop(text), problems
    except (PageChanged, *UNEXPECTED_FORM):
        return None, (*problems, Problem(part="the shop of the listing", facts=("shop",)))


def _shop(text: str) -> ListingShop:
    """The shop from the seller in the linked data of the page, which links the shop's page."""
    seller = first_block(LexborHTMLParser(text), "Offer")["seller"]
    if not isinstance(seller, dict) or seller.get("@type") != "RealEstateAgent":
        raise LookupError("the seller is no shop")
    link = seller["url"]
    if not isinstance(link, str) or not link.startswith(f"{SITE}/ejendomsmaegler/"):
        raise LookupError("the link of the shop")
    return ListingShop(link=link, name=seller.get("name") or None)


def shop_page_facts(text: str) -> ShopFacts:
    """What a page of one of EDC's shops states about the shop.

    The page keeps the shop in a data block that names its module, not in the linked data.
    """
    page = "the page of the shop"
    blocks = []
    for script in LexborHTMLParser(text).css('script[type="application/json"]'):
        try:
            block = json.loads(script.text())
        except ValueError:
            continue
        if isinstance(block, dict) and block.get("moduleName") == "ContactInformation":
            blocks.append(block)
            break
    if not blocks:
        raise PageChanged(page, "the data of the shop")
    [block] = blocks
    try:
        email, name = block["email"], block["name"]
    except KeyError as error:
        raise PageChanged(page, f"the data of the shop: {error}") from error
    if not isinstance(email, str) or not email.strip():
        raise PageChanged(page, "the address of the shop")
    return ShopFacts(
        name=name.strip() if isinstance(name, str) and name.strip() else None,
        email=" ".join(email.split()),
    )


# The rows of the page's fact tables that we have seen, by the site's own names. Some pages lack the optional
# ones.
_OPTIONAL_ROWS = frozenset(
    {
        "areaLand",
        "numberOfFloors",
        "yearRebuilt",
        "areaBasement",
        "areaWeighted",
        "balcony",
        "elevator",
        "basementRoom",
        "bicycleStorage",
        "doorPhone",
        "laundryRoom",
        "parentPurchaseSuitable",
        "petsAllowed",
        "cooperativeTechnicalPrice",
        "sharePayment",
        "priceWithLandTaxText",
    }
)
_KNOWN_ROWS = _OPTIONAL_ROWS | {
    "livingArea",
    "rooms",
    "yearBuilt",
    "energyRating",
    "salesPeriod",
    "price",
    "squareMeterPrice",
    "ownerExpensesTotalMonthly",
    "cashPriceChange",
    "priceHistoryLink",
}


_WIDE_ENOUGH = 1000


def _photos(page: _Page) -> tuple[Photo, ...]:
    """The page offers each photo in several sizes, and does not say what a photo shows."""
    found = []
    for name, is_plan in (("images", False), ("bluePrints", True)):
        for one in page.value(name) or ():
            if one["kind"] != "image":
                continue
            sizes = sorted(one["sources"], key=lambda size: size["width"])
            size = next((size for size in sizes if size["width"] >= _WIDE_ENOUGH), sizes[-1])
            found.append(Photo(url=size["src"], is_floor_plan=is_plan))
    return photos(found)


class _Page(NamedTuple):
    data: NextData
    case: dict[str, Any]  # what the page knows about the home
    rows: dict[str, str | None]  # the value in each row of the fact tables
    read_on: date

    @classmethod
    def of(cls, text: str, case: str, read_on: date) -> _Page:
        """Raises `WrongPage` when the page has no data about this case."""
        try:
            data = next_data(LexborHTMLParser(text))
            # The object around "vm" also holds the fact tables.
            view = next(one for one in data.objects() if _case_number(one.get("vm")) == case)
            rows = {
                one["caseFactsKey"]: one.get("value") for one in objects_in(view) if "caseFactsKey" in one
            }
        except (StopIteration, *UNEXPECTED_FORM) as error:
            raise WrongPage("EDC's page has no data for this home, or is no longer a listing page") from error
        return cls(data, view["vm"], rows, read_on)

    def is_at(self, address: Address) -> bool:
        try:
            street = street_without_village(self.value("address"))
            return self.value("zipCode") == address.postcode and is_same_address(street, address.street)
        except (PageChanged, *UNEXPECTED_FORM):
            return False

    def value(self, path: str) -> Any:
        """The value at a path such as "geoCoordinates.latitude". None when the page leaves it empty."""
        value: Any = self.case
        for name in path.split("."):
            if value is None:
                return None
            if name not in value:
                raise PageChanged(_LISTING_PAGE, f'"{path}"')
            value = value[name]
        return self.data.text(value) if isinstance(value, str) else value

    def row(self, name: str) -> str | None:
        """The value in this row. None when the page leaves the row out.

        When a row that every page had is missing, and the page has a row that we do not know, the row
        probably has a new name. That is a changed part.
        """
        if not self.rows:
            raise PageChanged(_LISTING_PAGE, "the facts about the home")
        if name not in self.rows and name not in _OPTIONAL_ROWS and self.rows.keys() - _KNOWN_ROWS:
            raise PageChanged(_LISTING_PAGE, f'the row "{name}"')
        return self.data.text(self.rows.get(name))


def _case_number(view: Any) -> str | None:
    return view.get("caseNumber") if isinstance(view, dict) else None


def _price(page: _Page) -> Decimal | None:
    """The page of a plot or a cooperative home has no row "price"."""
    return stated_number(page.row("price")) or json_number(page.value("price.value"))


def _rooms(page: _Page) -> int | None:
    """All rooms, from "6/4": 6 rooms, and 4 of them are bedrooms or the like."""
    return stated_whole((page.row("rooms") or "").partition("/")[0])


def _has_lift(page: _Page) -> bool | None:
    answer = page.row("elevator")
    return {"Ja": True, "Nej": False}[answer] if answer else None


def _coordinate(page: _Page, name: str) -> float | None:
    return float(page.value(f"geoCoordinates.{name}") or 0) or None


def _posted(page: _Page) -> date | None:
    """The page states "247 dage" for sale. Here 0 is a value: the home came today."""
    period = page.row("salesPeriod")
    if not period:
        return None
    days = re.fullmatch(r"([\d.]+) dage?", period)
    if days is None:
        raise ValueError("not a number of days")
    return page.read_on - timedelta(days=int(days[1].replace(".", "")))


def _text(page: _Page) -> str | None:
    parts = [plain_text(page.value(name)) for name in ("headline", "descriptionHtml")]
    return "\n\n".join(part for part in parts if part) or None


# How to read each listing field, the text and the photos. The page has no row for bathrooms or toilets, and
# we have not seen one for a garage or carport. The text and the photos can name one, but that is not a fact.
_FACTS: dict[str, Callable[[_Page], object]] = {
    "price": _price,
    "technical_price": lambda page: stated_number(page.row("cooperativeTechnicalPrice")),
    "owner_cost": lambda page: stated_number(page.row("ownerExpensesTotalMonthly")),
    "living_area": lambda page: stated_number(page.row("livingArea")),
    "plot_size": lambda page: stated_number(page.row("areaLand")),
    "rooms": _rooms,
    "floors": lambda page: stated_whole(page.row("numberOfFloors")),
    "floor": lambda page: floor_in(page.value("address")),
    "has_lift": _has_lift,
    "build_year": lambda page: stated_whole(page.row("yearBuilt")),
    "rebuilt_year": lambda page: stated_whole(page.row("yearRebuilt")),
    "energy_label": lambda page: energy_label(page.row("energyRating")),
    "latitude": lambda page: _coordinate(page, "latitude"),
    "longitude": lambda page: _coordinate(page, "longitude"),
    "posted": _posted,
    "text": _text,
    "photos": _photos,
}
