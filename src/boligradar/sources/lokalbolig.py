"""LokalBolig: the pages of the homes that the chain LokalBolig sells.

The parsers take text and return typed values, without network access.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from datetime import date, datetime
from decimal import Decimal
from typing import Any, NamedTuple

from selectolax.lexbor import LexborHTMLParser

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
    ShopFacts,
)
from boligradar.sources.base import PageChanged, TermsCheck, WrongPage
from boligradar.sources.nextjs import NextData, next_data
from boligradar.sources.page_facts import read_facts
from boligradar.sources.photos import photos
from boligradar.sources.polite import PoliteClient
from boligradar.sources.sitemap import PageClient, Sitemap
from boligradar.sources.values import (
    UNEXPECTED_FORM,
    danish_number,
    energy_label,
    floor_number,
    is_same_address,
    json_number,
    json_whole,
    plain_text,
    shop_facts,
)

SITE = "https://www.lokalbolig.dk"
_SITEMAP = "/bolig/sitemap.xml"
_CASE_LINK = re.compile(
    rf"{re.escape(SITE)}/bolig/[^?]*?"
    r"(?:/(?P<postcode>\d{4})/(?P<street>[^/?]+))?/(?P<case>\d{2}-\w+)/?"
)
_LISTING_PAGE = "LokalBolig's listing page"
_PARKING_WORDS = {"garage": ParkingKind.GARAGE, "carport": ParkingKind.CARPORT}
# The marks that a home for sale can have, from the scripts of the site. Most homes have no mark.
_FOR_SALE = {
    None,
    "NEW",
    "OPEN_HOUSE",
    "OPEN_HOUSE_NEW",
    "OPEN_HOUSE_PRICE_REDUCED",
    "PRICE_REDUCED",
    "UNDER_SALE",
}


class LokalBolig:
    name = "LokalBolig"
    terms = TermsCheck(
        checked=date(2026, 12, 27),
        result="No terms for use of the website found, by a web search and through the links on its pages. "
        "robots.txt allows everything except the cookie policy and the data policy.",
    )
    reader_version = 3

    def __init__(self, client: PageClient | None = None) -> None:
        self._client: PageClient = client or PoliteClient(SITE)
        self._sitemap = Sitemap(self._client, _SITEMAP, _CASE_LINK)

    def read(self, ref: ListingRef) -> ListingDetails | None:
        if ref.seller_listing is None or ref.seller_listing.source != self.name:
            raise ValueError("LokalBolig has pages for its own homes only")
        case = ref.seller_listing.external_id
        link = self._sitemap.find(case)
        return parse_listing(self._client.get(link), link, case, ref.address) if link else None

    def read_shop(self, link: str) -> ShopFacts:
        """The name and the address of the shop on its page on the chain's site."""
        return shop_facts(LexborHTMLParser(self._client.get(link)))

    def cases_at(self, address: Address) -> list[str]:
        return self._sitemap.cases_at(address)


def parse_listing(text: str, url: str, case: str, address: Address) -> ListingDetails:
    """The facts on the page of this case, and the parts of the page that look changed."""
    try:
        page = _Case.of(text)
        is_this_home = page.get("caseNumber").upper() == case and _is_at(page, address)
    except (PageChanged, *UNEXPECTED_FORM) as error:
        raise WrongPage("LokalBolig's page does not say in a known way which home it shows") from error
    if not is_this_home:
        raise WrongPage("LokalBolig's page shows another home")
    read, problems = read_facts(page, _FACTS)
    body, pictures, is_sold = read.pop("text", None), read.pop("photos", ()), None
    try:
        is_sold = _is_sold(page)
    except (PageChanged, *UNEXPECTED_FORM):
        problems += (Problem(part='"caseStatus.state"', facts=()),)
    shop, problems = _read_shop(text, case, problems)
    return ListingDetails(
        fields=ListingFields(**read),
        text=body,
        photos=pictures,
        url=url,
        is_sold=is_sold,
        shop=shop,
        problems=problems,
    )


def _read_shop(
    text: str, case: str, problems: tuple[Problem, ...]
) -> tuple[ListingShop | None, tuple[Problem, ...]]:
    """The shop that handles the sale. A broken part costs only this fact."""
    try:
        return _shop(text, case), problems
    except (PageChanged, *UNEXPECTED_FORM):
        return None, (*problems, Problem(part="the shop of the listing", facts=("shop",)))


def _shop(text: str, case: str) -> ListingShop:
    """The shop from the contact button of the page, and the office in the case number."""
    button = next(
        (
            one
            for one in LexborHTMLParser(text).css('a[href^="/ejendomsmaegler/"]')
            if "gtm-footer-shop-link" not in (one.attributes.get("class") or "")
        ),
        None,
    )
    link = (button.attributes.get("href") if button else None) or ""
    number, separator, _ = case.partition("-")
    if not link.startswith("/ejendomsmaegler/") or not separator or not number.isdigit():
        raise PageChanged(_LISTING_PAGE, "the shop of the listing")
    return ListingShop(
        number=number,
        link=link,
        name=_shop_name(button.text(strip=True) if button else None),
    )


def _shop_name(text: str | None) -> str | None:
    """The name of the shop after the word that asks the reader to contact it."""
    return text.removeprefix("Kontakt ").strip() or None if text else None


class _Case(NamedTuple):
    """The data of a case, or of an object inside it."""

    values: dict[str, Any]
    data: NextData

    @classmethod
    def of(cls, text: str) -> _Case:
        data = next_data(LexborHTMLParser(text))
        # The page also has basic data of similar homes. Only its own case has the name "case".
        for one in data.objects():
            if isinstance(case := one.get("case"), dict):
                return cls(case, data)
        raise PageChanged(_LISTING_PAGE, "the data of the case")

    def get(self, path: str) -> Any:
        """The value at a path such as "address.zip". None when the page leaves it empty.

        Raises `PageChanged` when the page does not have the name at all.
        """
        value: Any = self.values
        for name in path.split("."):
            if value is None:
                return None
            if name not in value:
                raise PageChanged(_LISTING_PAGE, f'"{path}"')
            value = value[name]
        return self.data.text(value) if isinstance(value, str) else value

    def objects(self, path: str) -> Iterator[_Case]:
        """The objects in the list at this path."""
        for values in self.get(path) or ():
            if not isinstance(values, dict):
                raise TypeError("not an object")
            yield _Case(values, self.data)


def _is_at(page: _Case, address: Address) -> bool:
    # The page also has "door", but that can hold the house number.
    house, inside = (
        " ".join(str(part) for name in names if (part := page.get(f"address.{name}")))
        for names in (("streetName", "streetNumber"), ("floor", "doorLocation"))
    )
    street = f"{house}, {inside}"
    return f"{page.get('address.zip'):04}" == address.postcode and is_same_address(street, address.street)


def _plot_size(page: _Case) -> Decimal | None:
    return None if _is_plot_shared(page) else json_number(page.get("plotArea"))


def _is_plot_shared(page: _Case) -> bool | None:
    """For a home in an association, the data has the plot of the whole association, and the page's own table
    leaves the row out. An index can show that plot as if it were the home's own.
    """
    is_shown = "Grundareal" in page.get("caseDataGeneral")
    return True if json_number(page.get("plotArea")) and not is_shown else None


def _has_lift(page: _Case) -> bool | None:
    """The table names a lift only for a home that has one, so a missing row is unknown."""
    return {"Ja": True, "Nej": False, None: None}[page.get("caseDataGeneral").get("Elevator")]


def _covered_parking(page: _Case) -> tuple[CoveredParking, ...] | None:
    """The garages and carports among the other buildings, such as "Garage" or "Integreret carport".

    A building that is named as both, or as one of them together with something else, has an area that we
    cannot divide. So its area is unknown.
    """
    found = []
    for building in page.objects("caseDataBuildings"):
        title = building.get("title") or ""
        words = re.findall(r"\w+", title.casefold())
        kinds = [kind for word, kind in _PARKING_WORDS.items() if any(one.endswith(word) for one in words)]
        is_shared = len(kinds) > 1 or bool(re.search(r"[/,+&]| og ", title))
        area = None if is_shared else danish_number(building.get("area"))
        found += [CoveredParking(kind=kind, area=area) for kind in kinds]
    return tuple(found) or None


def _photos(page: _Case) -> tuple[Photo, ...]:
    """The page has most photos twice, upright and lying. A drawing in the form SVG is no use to us."""
    found, places = [], set()
    for name, is_plan in (("pictures", False), ("floorplans", True)):
        for one in page.objects(name):
            place = name, one.get("order")
            if place in places or one.get("aiContent") != "none" or one.get("mimeType") == "image/svg+xml":
                continue
            places.add(place)
            found.append(Photo(url=one.get("url"), caption=one.get("title"), is_floor_plan=is_plan))
    return photos(found)


def _coordinate(page: _Case, name: str) -> float | None:
    number = json_number(page.get(f"coordinates.{name}"))
    return None if number is None else float(number)


def _posted(page: _Case) -> date | None:
    created = page.get("createdDate")
    return datetime.fromisoformat(created).date() if created else None


def _is_sold(page: _Case) -> bool | None:
    state = page.get("caseStatus.state")
    if state == "SOLD":
        return True
    return False if state in _FOR_SALE else None


def _text(page: _Case) -> str | None:
    texts = [page.get(name) for name in ("heading", "teaser", "body")]
    for section in page.objects("sections"):
        texts += [section.get("heading"), section.get("body")]
    texts += [page.get("areaHeading"), page.get("areaBody")]
    # The heading can be the teaser too, so each text counts once.
    return "\n\n".join(dict.fromkeys(part for text in texts if (part := plain_text(text)))) or None


# How to read each listing field, the text and the photos. The page states no year of rebuilding.
_FACTS: dict[str, Callable[[_Case], object]] = {
    "price": lambda page: json_number(page.get("cashPrice")),
    "technical_price": lambda page: json_number(page.get("technicalPrice")),
    "owner_cost": lambda page: json_number(page.get("monthlyOwnerCosts")),
    "living_area": lambda page: json_number(page.get("floorArea")),
    "plot_size": _plot_size,
    "is_plot_shared": _is_plot_shared,
    "rooms": lambda page: json_whole(page.get("roomCount")),
    "bathrooms": lambda page: json_whole(page.get("bathroomCount")),
    "toilets": lambda page: json_whole(page.get("toiletCount")),
    "floors": lambda page: json_whole(page.get("floorCount")),
    "floor": lambda page: floor_number(page.get("address.floor")),
    "has_lift": _has_lift,
    "build_year": lambda page: json_whole(page.get("yearOfConstruction")),
    "energy_label": lambda page: energy_label(page.get("energyRating")),
    "latitude": lambda page: _coordinate(page, "latitude"),
    "longitude": lambda page: _coordinate(page, "longitude"),
    "posted": _posted,
    "covered_parking": _covered_parking,
    "text": _text,
    "photos": _photos,
}
