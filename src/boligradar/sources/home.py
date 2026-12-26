"""home: the pages of the homes that the chain home sells.

The parsers take text and return typed values, without network access.
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal
from typing import Any, NamedTuple, Protocol

from selectolax.lexbor import LexborHTMLParser

from boligradar.model import (
    Address,
    CoveredParking,
    ListingDetails,
    ListingFields,
    ListingRef,
    ParkingKind,
    Problem,
)
from boligradar.sources.base import PageChanged, SourceError, TermsCheck, WrongPage
from boligradar.sources.polite import PoliteClient
from boligradar.sources.values import UNEXPECTED_FORM, energy_label, plain_text, positive

SITE = "https://home.dk"
_SITEMAP = "/sitemaps/case.xml"
_CASE_LINK = re.compile(rf"<loc>\s*({re.escape(SITE)}/salg/[^<\s]*/sag-(\d+)/?)\s*</loc>")
# A date before this one is an empty value of the site's own system, which writes the year 1.
_FIRST_YEAR = 1000


class Client(Protocol):
    def get(self, path: str) -> str: ...


class HomeAgent:
    name = "home"
    terms = TermsCheck(
        checked=date(2026, 12, 26),
        result="No terms for use of the website found, by a web search and through the links on its pages. "
        "robots.txt allows everything.",
    )
    reader_version = 1

    def __init__(self, client: Client | None = None) -> None:
        self._client: Client = client or PoliteClient(SITE)
        self._links: dict[str, str] | SourceError | None = None

    def read(self, ref: ListingRef) -> ListingDetails | None:
        if ref.seller_listing is None or ref.seller_listing.source != self.name:
            raise ValueError("home has pages for its own homes only")
        case = ref.seller_listing.external_id
        link = self._case_links().get(case)
        return parse_listing(self._client.get(link), link, case, ref.address) if link else None

    def _case_links(self) -> dict[str, str]:
        """The links in the sitemap. It is read once, also when that fails."""
        if self._links is None:
            try:
                self._links = parse_sitemap(self._client.get(_SITEMAP))
            except SourceError as error:
                self._links = error
        if isinstance(self._links, SourceError):
            raise self._links
        return self._links


def parse_sitemap(text: str) -> dict[str, str]:
    """The link of each case, by case number."""
    links = {case: html.unescape(link) for link, case in _CASE_LINK.findall(text)}
    if not links:
        raise PageChanged("home's sitemap", "a link to a case")
    return links


def parse_listing(text: str, url: str, case: str, address: Address) -> ListingDetails:
    """The facts on the page of this case, and the parts of the page that look changed."""
    page = _case(text, case)
    try:
        is_this_home = page.get("id") == case and _is_at(page, address)
    except (PageChanged, *UNEXPECTED_FORM) as error:
        raise WrongPage("home's page does not say in a known way which home it shows") from error
    if not is_this_home:
        raise WrongPage("home's page shows another home")
    fields: dict[str, Any] = {}
    problems = []
    for fact, read in _FACTS.items():
        try:
            fields[fact] = read(page)
        except PageChanged as error:
            problems.append(Problem(part=error.missing, facts=(fact,)))
        except UNEXPECTED_FORM:
            problems.append(Problem(part=f"the value for {fact.replace('_', ' ')}", facts=(fact,)))
    body = is_sold = None
    try:
        body = _text(page)
    except (PageChanged, *UNEXPECTED_FORM):
        problems.append(Problem(part="the text", facts=("text",)))
    try:
        is_sold = _yes_or_no(page.get("isSold"))
    except (PageChanged, *UNEXPECTED_FORM):
        problems.append(Problem(part='"isSold"', facts=()))
    return ListingDetails(
        fields=ListingFields(**fields), text=body, url=url, is_sold=is_sold, problems=tuple(problems)
    )


class _Case(NamedTuple):
    """The data of one case, in Nuxt's format.

    `values` is a flat list. Each value inside an object or a list is the position of the real value.
    """

    values: list[Any]
    root: dict[str, int]

    def get(self, path: str) -> Any:
        """The value at a path such as "stats.rooms". None when the page leaves it empty.

        Raises `PageChanged` when the page does not have the name at all.
        """
        value: Any = self.root
        for name in path.split("."):
            if value is None:
                return None
            if name not in value:
                raise PageChanged(_LISTING_PAGE, f'"{path}"')
            value = _at(self.values, value[name])
        return value


_LISTING_PAGE = "home's listing page"
_WRAPPERS = {"Reactive", "ShallowReactive", "Ref", "ShallowRef"}


def _at(values: list[Any], position: int) -> Any:
    """The value at this position. A negative position stands for a missing value."""
    if position < 0:
        return None
    value = values[position]
    is_wrapped = isinstance(value, list) and len(value) == 2 and value[0] in _WRAPPERS
    return values[value[1]] if is_wrapped else value


def _case(text: str, case: str) -> _Case:
    script = LexborHTMLParser(text).css_first("script#__NUXT_DATA__")
    try:
        values = json.loads(script.text() if script else "")
        data = _at(values, _at(values, 0)["data"])
        found = _at(values, data[f"case-{case}"])
    except UNEXPECTED_FORM as error:
        raise WrongPage("home's page has no data for this home, or is no longer a listing page") from error
    if not isinstance(found, dict):
        raise WrongPage("home's page has no data for this home")
    return _Case(values, found)


def _is_at(page: _Case, address: Address) -> bool:
    """Whether the page shows this address. Sources differ in spaces, points and capitals only."""
    names = ("road", "houseNumber", "floor", "door")
    street = " ".join(str(part) for name in names if (part := page.get(f"address.{name}")))
    postcode = str(page.get("address.postalCode"))
    return (_letters(street), postcode) == (_letters(address.street), address.postcode)


def _letters(street: str) -> str:
    return re.sub(r"[\W_]", "", street.casefold()).replace("aa", "å").replace("é", "e")


def _number(value: Any) -> Decimal | None:
    """Zero means that nothing is stated. home writes it for a price that it does not have."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError("not a number")
    return positive(Decimal(str(value)))


def _whole(value: Any) -> int | None:
    number = _number(value)
    return None if number is None else int(number)


def _yes_or_no(value: Any) -> bool | None:
    if value is None or isinstance(value, bool):
        return value
    raise TypeError("not a yes or no")


def _date(value: Any) -> date | None:
    if value is None:
        return None
    read = datetime.fromisoformat(value).date()
    return read if read.year >= _FIRST_YEAR else None


def _build_year(page: _Case) -> int | None:
    built = _date(page.get("stats.yearBuilt"))
    return built.year if built else None


def _coordinate(value: Any) -> float | None:
    number = _number(value)
    return None if number is None else float(number)


def _covered_parking(page: _Case) -> tuple[CoveredParking, ...] | None:
    """The garage can be stated without its area. The page has no such statement about a carport."""
    has_garage = _yes_or_no(page.get("stats.hasGarage"))
    garage, carport = _number(page.get("stats.garageArea")), _number(page.get("stats.carportArea"))
    found = []
    if has_garage or garage:
        found.append(CoveredParking(kind=ParkingKind.GARAGE, area=garage))
    if carport:
        found.append(CoveredParking(kind=ParkingKind.CARPORT, area=carport))
    return tuple(found) or None


def _text(page: _Case) -> str | None:
    names = ("headline", "subHeadline", "salesPresentationDescription")
    parts = [plain_text(page.get(name)) for name in names]
    return "\n\n".join(part for part in parts if part) or None


# How to read each listing field. The page does not state the number of toilets.
_FACTS: dict[str, Callable[[_Case], object]] = {
    "price": lambda page: _number(page.get("offer.cashPrice.amount")),
    "owner_cost": lambda page: _number(page.get("offer.ownerCostsTotalMonthlyAmount.amount")),
    "living_area": lambda page: _number(page.get("stats.floorArea")),
    "plot_size": lambda page: _number(page.get("stats.plotArea")),
    "rooms": lambda page: _whole(page.get("stats.rooms")),
    "bathrooms": lambda page: _whole(page.get("stats.bathrooms")),
    "floors": lambda page: _whole(page.get("stats.floors")),
    "build_year": _build_year,
    "energy_label": lambda page: energy_label(page.get("stats.energyLabel")),
    "latitude": lambda page: _coordinate(page.get("address.latitude")),
    "longitude": lambda page: _coordinate(page.get("address.longitude")),
    "posted": lambda page: _date(page.get("listingDate")),
    "covered_parking": _covered_parking,
}
