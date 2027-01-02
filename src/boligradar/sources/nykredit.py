"""The pages of the chains of Nykredit: Nybolig and Estate.

The sites of both have the same sitemaps and data, and almost the same pages. `PageForm` holds the rest.

The parsers take text and return typed values, without network access.
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any, NamedTuple

from selectolax.lexbor import LexborHTMLParser, LexborNode

from boligradar.model import (
    Address,
    HomeType,
    ListingDetails,
    ListingFields,
    ListingRef,
    ListingShop,
    Photo,
    ShopFacts,
)
from boligradar.sources.base import PageChanged, TermsCheck, WrongPage
from boligradar.sources.page_facts import read_facts
from boligradar.sources.photos import photos, smaller
from boligradar.sources.polite import PoliteClient
from boligradar.sources.sitemap import PageClient, Sitemap
from boligradar.sources.values import (
    UNEXPECTED_FORM,
    floor_number,
    is_same_address,
    linked_data,
    plain_text,
    positive,
    shop_facts,
    stated_number,
    stated_whole,
    street_in,
)

# The sitemap files of each home type.
_SITEMAPS = {
    HomeType.HOUSE: ("cases-villa.xml",),
    HomeType.TERRACED_HOUSE: ("cases-terracedhouse.xml",),
    HomeType.APARTMENT: ("cases-condo.xml", "cases-villaapartment.xml"),
    HomeType.HOLIDAY_HOME: ("cases-vacationhousing.xml",),
    HomeType.COOPERATIVE_HOME: ("cases-housingcooperative.xml",),
    HomeType.PLOT: ("cases-allyearroundplot.xml", "cases-vacationplot.xml"),
}
_LISTING_PAGE = "the listing page"
_YEARS = re.compile(r"(\d{4})?\s*(?:/\s*(\d{4})?)?")

# The labels that we have seen, on the pages of one chain or both.
_HOME_LABELS = frozenset(
    {
        "Boligtype",
        "Kontantpris",
        "Boligareal",
        "Kælderstørrelse",
        "Stue/Værelser",
        "Plan",
        "Etage",
        "Bygget/Ombygget",
        "Grundstørrelse",
        "Energimærke",
        "Energiforbedring",
    }
)
_ECONOMY_LABELS = frozenset(
    {
        "Kontantpris",
        "Teknisk pris",
        "Ejerudgift pr. md.",
        "Boligydelse pr. md.",
        "Udbetaling",
        "Brutto ekskl. ejerudgift",
        "Netto ekskl. ejerudgift",
    }
)


class Table(NamedTuple):
    """Where a group of facts stands: a row for each fact, with a label and a value."""

    name: str
    rows: str  # the selector of a row
    cells: str  # the selector of the label and the value in a row
    known: frozenset[str]  # the labels that we have seen


def home_table(rows: str, cells: str) -> Table:
    """The facts about the home, at these selectors."""
    return Table("the facts about the home", rows, cells, _HOME_LABELS)


def economy_table(cells: str) -> Table:
    """The costs of the home. Only the cells differ between the chains."""
    return Table('the table "Økonomien i boligen"', ".financial-detail__line-wrap", cells, _ECONOMY_LABELS)


class PageForm(NamedTuple):
    """What differs between the pages of the chains."""

    home: Table
    economy: Table
    energy_label: Callable[[LexborNode], str | None]  # reads the value of the row "Energimærke"
    place: str  # the selector of an element with the coordinates
    latitude: str  # the attribute of that element
    longitude: str


class NykreditChain:
    """Reads the pages of one chain. A subclass names the chain and the form of its pages."""

    name: str
    terms: TermsCheck
    reader_version: int
    site_name: str  # the chain in the address of the site and of its sitemaps
    form: PageForm

    def __init__(self, client: PageClient | None = None) -> None:
        self._client: PageClient = client or PoliteClient(self._site())
        self._sitemaps = {
            home_type: [
                Sitemap(self._client, f"/sitemaps/{self.site_name}/{file}", self._case_link())
                for file in files
            ]
            for home_type, files in _SITEMAPS.items()
        }

    @classmethod
    def _site(cls) -> str:
        return f"https://www.{cls.site_name}.dk"

    @classmethod
    def _case_link(cls) -> re.Pattern[str]:
        return re.compile(rf"{re.escape(cls._site())}/[^?]*/(?P<case>\w+)/?")

    def read(self, ref: ListingRef) -> ListingDetails | None:
        if ref.seller_listing is None or ref.seller_listing.source != self.name:
            raise ValueError(f"{self.name} has pages for its own homes only")
        case = ref.seller_listing.external_id
        links = (sitemap.find(case) for sitemap in self._sitemaps[ref.home_type])
        link = next((link for link in links if link), None)
        return self.parse_listing(self._client.get(link), link, case, ref.address) if link else None

    def read_shop(self, link: str) -> ShopFacts:
        """The name and the address of the shop on its page on the chain's site."""
        return shop_facts(LexborHTMLParser(self._client.get(link)))

    @classmethod
    def parse_listing(cls, text: str, url: str, case: str, address: Address) -> ListingDetails:
        """The facts on the page of this case, and the parts of the page that look changed."""
        page = _Page.of(text, cls.form)
        if page.case(cls._case_link()) != case or not page.is_at(address):
            raise WrongPage(f"{cls.name}'s page shows another home, or is no longer a listing page")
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
    linked: dict[str, dict[str, Any]]  # the JSON-LD blocks by type
    form: PageForm

    @classmethod
    def of(cls, text: str, form: PageForm) -> _Page:
        tree = LexborHTMLParser(text)
        return cls(tree, linked_data(tree), form)

    def case(self, link: re.Pattern[str]) -> str | None:
        """The case number in the link that the page gives for itself."""
        canonical = self.tree.css_first('link[rel="canonical"]')
        match = link.fullmatch((canonical.attributes.get("href") if canonical else None) or "")
        return match["case"] if match else None

    def is_at(self, address: Address) -> bool:
        try:
            stated = self.data("mainEntity.address")
            # Only the name has floor and door: "Prøvevej 7, 2. tv., 8000 Aarhus C".
            street = street_in(self.data("mainEntity.name"), stated["postalCode"], stated["addressLocality"])
            return stated["postalCode"] == address.postcode and is_same_address(
                street or stated["streetAddress"], address.street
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

    def row(self, table: Table, label: str, *, is_optional: bool = False) -> LexborNode | None:
        """The element of the value beside this label. None when the page leaves the row out.

        All pages that we have seen have the row, unless it is optional. So when it is missing and the table
        has a label that we do not know, the row probably has a new name. That is a changed part.
        """
        rows = {}
        for row in self.tree.css(table.rows):
            cells = row.css(table.cells)
            if len(cells) == 2:
                rows[cells[0].text(strip=True).rstrip(": ")] = cells[1]
        if not rows:
            raise PageChanged(_LISTING_PAGE, table.name)
        if label not in rows and not is_optional and rows.keys() - table.known:
            raise PageChanged(_LISTING_PAGE, f'the row "{label}"')
        return rows.get(label)

    def about_home(self, label: str, *, is_optional: bool = False) -> str | None:
        row = self.row(self.form.home, label, is_optional=is_optional)
        return row.text(strip=True) if row is not None else None

    def cost(self, label: str, *, is_optional: bool = False) -> str | None:
        row = self.row(self.form.economy, label, is_optional=is_optional)
        return row.text(strip=True) if row is not None else None


def _owner_cost(page: _Page) -> Decimal | None:
    """The page of a cooperative home has the fee to the association in its place."""
    fee = page.cost("Boligydelse pr. md.", is_optional=True)
    return stated_number(fee or page.cost("Ejerudgift pr. md."))


def _floor(page: _Page) -> int | None:
    """The row is only on the pages of apartments."""
    return floor_number(page.about_home("Etage", is_optional=True))


def _plot_size(page: _Page) -> Decimal | None:
    """The page of an apartment can leave the row out."""
    is_apartment = page.about_home("Etage", is_optional=True) is not None
    return stated_number(page.about_home("Grundstørrelse", is_optional=is_apartment))


def _rooms(page: _Page) -> int | None:
    """The total in the data. The row "Stue/Værelser" can say "0/0" for a home whose data has the rooms."""
    rooms = page.data("mainEntity.numberOfRooms")
    number = positive(Decimal(str(rooms))) if rooms is not None else None
    return None if number is None else int(number)


def _years(page: _Page) -> tuple[int | None, int | None]:
    """The build year and the year of rebuilding, from a value such as "1905/1965"."""
    label = "Bygget/Ombygget"
    match = _YEARS.fullmatch(page.about_home(label) or "")
    if match is None:
        raise PageChanged(_LISTING_PAGE, f'the row "{label}"')
    built, rebuilt = (int(year or 0) or None for year in match.groups())
    return built, rebuilt


def _energy_label(page: _Page) -> str | None:
    row = page.row(page.form.home, "Energimærke")
    return page.form.energy_label(row) if row is not None else None


def _coordinate(page: _Page, name: str) -> float | None:
    place = page.tree.css_first(page.form.place)
    if place is None or name not in place.attributes:
        raise PageChanged(_LISTING_PAGE, "the map")
    return float(place.attributes[name] or 0) or None


def _posted(page: _Page) -> date | None:
    posted = page.data("datePosted")
    return date.fromisoformat(posted) if posted else None


def _shop(page: _Page) -> ListingShop:
    """The shop that handles the sale, from a tracking script and the link to the shop's page."""
    scripts = " ".join(one.text() for one in page.tree.css("script"))
    number = re.search(r"vt\.tracking\.brokerId = '([^']*)'", scripts)
    name = re.search(r"vt\.tracking\.brokerName = '([^']*)'", scripts)
    link = page.tree.css_first("a.broker-details__contact-businessname")
    href = (link.attributes.get("href") if link else None) or ""
    if number is None or name is None or not href.startswith("/ejendomsmaeglere/"):
        raise PageChanged(_LISTING_PAGE, "the shop of the listing")
    return ListingShop(number=number[1], link=href, name=html.unescape(name[1]) or None)


def _text(page: _Page) -> str | None:
    """The page's own text. The copy in its data has no line breaks."""
    body = page.tree.css_first(".property-description__text-container .wysiwyg")
    if body is None:
        raise PageChanged(_LISTING_PAGE, "the text")
    title = page.tree.css_first(".property-description__text-container h2")
    parts = [title.text(strip=True) if title else None, plain_text(body.html)]
    return "\n\n".join(part for part in parts if part) or None


def _photos(page: _Page) -> tuple[Photo, ...]:
    """The photos of the slider at the top. Each one names the room, and a computer-made one says so."""
    return photos(
        Photo(
            url=smaller(image.attributes.get("src") or ""),
            caption=image.attributes.get("data-image-type"),
            is_floor_plan=is_plan,
        )
        for selector, is_plan in (("img.slider-image__image", False), ("img.floorplan__drawing", True))
        for image in page.tree.css(selector)
    )


# How to read each listing field, the text and the photos. The pages do not state bathrooms or toilets, and
# we have not seen a row for a garage or carport. The text and the photos can name one, but that is not a
# fact.
_FACTS: dict[str, Callable[[_Page], object]] = {
    "price": lambda page: stated_number(page.cost("Kontantpris")),
    "technical_price": lambda page: stated_number(page.cost("Teknisk pris", is_optional=True)),
    "owner_cost": _owner_cost,
    "living_area": lambda page: stated_number(page.about_home("Boligareal")),
    "plot_size": _plot_size,
    "rooms": _rooms,
    "floors": lambda page: stated_whole(page.about_home("Plan", is_optional=True)),
    "floor": _floor,
    "build_year": lambda page: _years(page)[0],
    "rebuilt_year": lambda page: _years(page)[1],
    "energy_label": _energy_label,
    "latitude": lambda page: _coordinate(page, page.form.latitude),
    "longitude": lambda page: _coordinate(page, page.form.longitude),
    "posted": _posted,
    "shop": _shop,
    "text": _text,
    "photos": _photos,
}
