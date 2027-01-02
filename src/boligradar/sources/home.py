"""home: an index of homes from many agents, and the pages of the homes that the chain home sells.

The parsers take text and return typed values, without network access.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterable, Iterator
from datetime import date, datetime
from typing import Any, NamedTuple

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
    ListingShop,
    ParkingKind,
    Photo,
    Problem,
    ShopFacts,
    UnreadableEntry,
)
from boligradar.sources.base import (
    AreaNotCovered,
    PageChanged,
    PageMissing,
    SourceError,
    TermsCheck,
    WrongPage,
)
from boligradar.sources.case_numbers import chain_of, seller_listing
from boligradar.sources.home_places import (
    MUNICIPALITY_PATHS,
    parse_sitemap_index,
    parse_towns,
    towns_of,
)
from boligradar.sources.nuxt import Node, page_data
from boligradar.sources.photos import photos, smaller
from boligradar.sources.polite import PoliteClient
from boligradar.sources.sitemap import PageClient, Sitemap
from boligradar.sources.values import (
    UNEXPECTED_FORM,
    energy_label,
    first_block,
    floor_in,
    is_same_address,
    json_number,
    json_whole,
    plain_text,
    shop_facts,
    street_in,
    yes_or_no,
)

SITE = "https://home.dk"
_SITEMAP = "/sitemaps/case.xml"
_TOWN_SITEMAPS = "/sitemaps/seo-landing-pages.xml"
# The names of each home type in the links.
_CATEGORIES = {
    HomeType.HOUSE: ("villa",),
    HomeType.TERRACED_HOUSE: ("raekkehus",),
    HomeType.APARTMENT: ("lejlighed", "villalejlighed"),
    HomeType.HOLIDAY_HOME: ("fritidsbolig",),
    HomeType.COOPERATIVE_HOME: ("andelsbolig",),
    HomeType.PLOT: ("helaarsgrund", "fritidsgrund"),
}
_ALL_YEAR_PLOT, _HOLIDAY_PLOT = "AllYearRoundPlot", "AllotmentPlot"
# The names in the data of a result page.
_HOME_TYPES = {
    "Villa": HomeType.HOUSE,
    "TerracedHouse": HomeType.TERRACED_HOUSE,
    "Condo": HomeType.APARTMENT,
    "VillaApartment": HomeType.APARTMENT,
    "AllotmentHut": HomeType.HOLIDAY_HOME,
    "HousingCooperative": HomeType.COOPERATIVE_HOME,
    _ALL_YEAR_PLOT: HomeType.PLOT,
    _HOLIDAY_PLOT: HomeType.PLOT,
}
_CASE_LINK = re.compile(rf"{re.escape(SITE)}/salg/.*/sag-(?P<case>\d+)/?")
# A date before this one is an empty value of the site's own system, which writes the year 1.
_FIRST_YEAR = 1000
# Homes can appear or disappear while we read the pages, so a few may be missing from the total.
_TOLERATED_LOSS = 0.05


class ResultPage(NamedTuple):
    total: int  # how many homes the whole result has
    has_next: bool
    shown: list[str | None]  # the ID of each home on this page. None when we cannot read the ID
    homes: list[ListingRef | UnreadableEntry]  # without those that are not for sale, or of another type


class HomeAgent:
    name = "home"
    terms = TermsCheck(
        checked=date(2026, 12, 26),
        result="No terms for use of the website found, by a web search and through the links on its pages. "
        "robots.txt allows everything on home.dk.",
    )
    reader_version = 5

    def __init__(self, client: PageClient | None = None) -> None:
        self._client: PageClient = client or PoliteClient(SITE)
        self._sitemap = Sitemap(self._client, _SITEMAP, _CASE_LINK)
        self._towns: dict[str, set[str]] | None = None
        self._checked_categories: set[str] = set()
        # The homes of each town page, or None when it is missing. Hundreds of postcodes can share a town.
        self._in_town: dict[str, list[ListingRef | UnreadableEntry] | None] = {}

    def search(self, area: Area, home_types: set[HomeType]) -> Iterator[ListingRef | UnreadableEntry]:
        categories = [
            name for home_type, names in _CATEGORIES.items() if home_type in home_types for name in names
        ]
        given: set[str] = set()
        has_page = False
        for place in self._places(area):
            for category in categories:
                try:
                    for home in self._homes_at(f"/til-salg/{category}/{place}/", area):
                        # A town page has homes of all postcodes of the town.
                        is_outside = (
                            isinstance(home, ListingRef)
                            and area.kind is AreaKind.POSTCODE
                            and home.address.postcode != area.code
                        )
                        if is_outside or home.external_id in given:
                            continue
                        if home.external_id is not None:
                            given.add(home.external_id)
                        yield home
                    has_page = True
                except PageMissing:
                    self._check_category(category)
        if categories and not has_page and area.kind is AreaKind.MUNICIPALITY:
            self._check_municipality(area, categories)

    def _homes_at(self, path: str, area: Area) -> Iterable[ListingRef | UnreadableEntry]:
        """The homes of a result. That of a town is read once. Raises `PageMissing` as `_results` does."""
        if area.kind is not AreaKind.POSTCODE:
            return self._results(path, area)
        if path not in self._in_town:
            try:
                self._in_town[path] = list(self._results(path, area))
            except PageMissing:
                self._in_town[path] = None
        homes = self._in_town[path]
        if homes is None:
            raise PageMissing(f"{path} answered 404")
        return homes

    def _results(self, path: str, area: Area) -> Iterator[ListingRef | UnreadableEntry]:
        """The homes on all pages of a result. Raises `PageMissing` when the result has no page."""
        seen: set[str] = set()
        unnamed = 0
        number = 1
        while True:
            try:
                text = self._client.get(path if number == 1 else f"{path}?page={number}")
            except PageMissing as error:
                if number == 1:
                    raise
                raise SourceError(f"home's result has no page {number}, but it was announced") from error
            page = parse_results(text)
            yield from page.homes
            seen.update(one for one in page.shown if one is not None)
            unnamed += page.shown.count(None)
            if not page.has_next or not page.shown:
                break
            number += 1
        found = len(seen) + unnamed
        if page.total - found > max(2, page.total * _TOLERATED_LOSS):
            raise SourceError(f"home announced {page.total} homes in {area}, but showed {found}")

    def _check_category(self, category: str) -> None:
        """home answers 404 when a place has no homes of a type, and also for a link that it does not know.

        So the page for the whole country must exist. Otherwise the links have changed.
        """
        if category in self._checked_categories:
            return
        try:
            self._client.get(f"/til-salg/{category}/")
        except PageMissing as error:
            raise PageChanged("home's site", f'the page "/til-salg/{category}/"') from error
        self._checked_categories.add(category)

    def _check_municipality(self, area: Area, tried: Collection[str]) -> None:
        """A municipality can have no apartments, but it always has houses. Otherwise its link has changed."""
        [houses] = _CATEGORIES[HomeType.HOUSE]
        missing = PageChanged("home's site", f"a page with the homes in {area}")
        if houses in tried:
            raise missing
        try:
            self._client.get(f"/til-salg/{houses}/{MUNICIPALITY_PATHS[area.code]}/")
        except PageMissing as error:
            raise missing from error

    def _places(self, area: Area) -> list[str]:
        """The parts of the links that together cover the area."""
        if area.kind is AreaKind.MUNICIPALITY:
            return [MUNICIPALITY_PATHS[area.code]]
        towns = towns_of(area.code, self._sitemap.links.values())
        paths = {path for town in towns for path in self._town_paths().get(town, ())}
        if not paths:
            raise AreaNotCovered(
                "home has no page for this postcode that we can find. Its municipality can be used instead"
            )
        return sorted(paths)

    def _town_paths(self) -> dict[str, set[str]]:
        if self._towns is None:
            towns: dict[str, set[str]] = {}
            for sitemap in parse_sitemap_index(self._client.get(_TOWN_SITEMAPS)):
                for town, paths in parse_towns(self._client.get(sitemap)).items():
                    towns.setdefault(town, set()).update(paths)
            self._towns = towns
        return self._towns

    def read(self, ref: ListingRef) -> ListingDetails | None:
        if ref.seller_listing is None or ref.seller_listing.source != self.name:
            raise ValueError("home has pages for its own homes only")
        case = ref.seller_listing.external_id
        link = ref.url if ref.own else self._sitemap.find(case)
        return parse_listing(self._client.get(link), link, case, ref.address) if link else None

    def read_shop(self, link: str) -> ShopFacts:
        """The name and the address of the shop on its page on the chain's site."""
        return shop_facts(LexborHTMLParser(self._client.get(link)), email="contactPoint.email")


def parse_results(text: str) -> ResultPage:
    """One page of homes for sale in a place."""
    try:
        data = page_data(text, _RESULT_PAGE)
        # The name ends with a page number, which is 1 on every page.
        name = next((name for name in data.root if name.startswith("case-catalog-search")), None)
        if name is None:
            raise PageChanged(_RESULT_PAGE, "the list of homes")
        items = list(data.objects(f"{name}.results"))
        total, has_next = data.get(f"{name}.total"), data.get(f"{name}.hasNextPage")
    except UNEXPECTED_FORM as error:
        raise PageChanged(_RESULT_PAGE, "the list of homes") from error
    if not isinstance(total, int) or not isinstance(has_next, bool):
        raise PageChanged(_RESULT_PAGE, "the number of homes")
    homes = [_entry(item) for item in items]
    return ResultPage(total, has_next, [_entry_id(item) for item in items], [home for home in homes if home])


_RESULT_PAGE = "home's result page"


def _entry_id(item: Node) -> str | None:
    try:
        return str(item.get("id") or "") or None
    except PageChanged:
        return None


def _entry(item: Node) -> ListingRef | UnreadableEntry | None:
    """One home of the result page. None when it is not for sale now, or its type is not one of ours."""
    try:
        return _listing_ref(item)
    except PageChanged as error:
        reason = f"{error.missing} is missing"
    except UNEXPECTED_FORM:
        reason = "a value has an unexpected form"
    return UnreadableEntry(external_id=_entry_id(item), reason=reason)


def _listing_ref(item: Node) -> ListingRef | None:
    home_type = _HOME_TYPES.get(item.get("type"))
    is_other = any(item.get(name) for name in ("isRentalCase", "isBusinessCase", "isComingSoon"))
    if home_type is None or is_other or (item.get("isPlot") and home_type.has_building):
        return None
    case = _entry_id(item)
    if case is None:
        raise PageChanged(_RESULT_PAGE, '"id"')
    is_own = yes_or_no(item.get("isExternal")) is False
    url = item.get("url") if not is_own else f"{SITE}/{item.get('url').lstrip('/')}"
    if not url.startswith("https://"):
        raise ValueError("not a link")
    address = _entry_address(item, is_plot=home_type is HomeType.PLOT)
    return ListingRef(
        source=HomeAgent.name,
        external_id=case,
        case_number=case,
        url=url,
        seller_listing=ListingId(source=HomeAgent.name, external_id=case) if is_own else seller_listing(case),
        agent=HomeAgent.name if is_own else chain_of(case),
        address=address,
        home_type=home_type,
        fields=ListingFields(
            price=json_number(item.get("offer.price.amount")),
            living_area=json_number(item.get("stats.floorArea")),
            plot_size=json_number(item.get("stats.plotArea")),
            latitude=_coordinate(item.get("address.latitude")),
            longitude=_coordinate(item.get("address.longitude")),
            floor=floor_in(address.street) if home_type.is_shared else None,
            is_for_all_year={_ALL_YEAR_PLOT: True, _HOLIDAY_PLOT: False}.get(item.get("type")),
        ),
    )


def _entry_address(item: Node, *, is_plot: bool) -> Address:
    postcode, city = item.get("address.postalCode"), item.get("address.city")
    full = item.get("address.full")
    # Only the words after the road can tell two plots apart, such as "Prøvevej, Grund 4".
    street = full.rpartition(f", {postcode}")[0] or None if is_plot else street_in(full, postcode, city)
    if street is None or not re.fullmatch(r"\d{4}", postcode):
        raise PageChanged(_RESULT_PAGE, "the address")
    return Address(street=street, postcode=postcode, city=city)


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
    pictures: tuple[Photo, ...] = fields.pop("photos", ())
    try:
        body = _text(page)
    except (PageChanged, *UNEXPECTED_FORM):
        problems.append(Problem(part="the text", facts=("text",)))
    try:
        is_sold = yes_or_no(page.get("isSold"))
    except (PageChanged, *UNEXPECTED_FORM):
        problems.append(Problem(part='"isSold"', facts=()))
    shop, problems = _read_shop(text, problems)
    return ListingDetails(
        fields=ListingFields(**fields),
        text=body,
        photos=pictures,
        url=url,
        is_sold=is_sold,
        shop=shop,
        problems=tuple(problems),
    )


def _read_shop(text: str, problems: list[Problem]) -> tuple[ListingShop | None, list[Problem]]:
    """The shop that handles the sale. A broken part costs only this fact."""
    try:
        return _shop(text), problems
    except (PageChanged, *UNEXPECTED_FORM):
        problems.append(Problem(part="the shop of the listing", facts=("shop",)))
        return None, problems


def _shop(text: str) -> ListingShop:
    """The shop from the linked data of the page, which holds its number, its name and its page."""
    seller = first_block(LexborHTMLParser(text), "RealEstateListing")["offers"]["seller"]
    if not isinstance(seller, dict) or seller.get("@type") != "RealEstateAgent":
        raise LookupError("the seller is no shop")
    link = seller["url"]
    if not isinstance(link, str) or not link.startswith(f"{SITE}/"):
        raise LookupError("the link of the shop")
    return ListingShop(number=str(seller["branchCode"]), link=link, name=seller.get("name") or None)


_LISTING_PAGE = "home's listing page"


def _case(text: str, case: str) -> Node:
    try:
        name = f"case-{case}"
        data = page_data(text, _LISTING_PAGE)
        found = Node(_LISTING_PAGE, data.values, data.get(name))
    except (PageChanged, *UNEXPECTED_FORM) as error:
        raise WrongPage("home's page has no data for this home, or is no longer a listing page") from error
    if not isinstance(found.root, dict):
        raise WrongPage("home's page has no data for this home")
    return found


def _is_at(page: Node, address: Address) -> bool:
    """Whether the page shows this address."""
    street = _street(page)
    if street is None:
        raise PageChanged(_LISTING_PAGE, "the address")
    return page.get("address.postalCode") == address.postcode and is_same_address(street, address.street)


def _street(page: Node) -> str | None:
    """The street with floor and door. "address.floor" is empty for the ground floor, so it is no help."""
    return street_in(*(page.get(f"address.{name}") for name in ("full", "postalCode", "city")))


def _date(value: Any) -> date | None:
    if value is None:
        return None
    read = datetime.fromisoformat(value).date()
    return read if read.year >= _FIRST_YEAR else None


def _year(page: Node, path: str) -> int | None:
    """The site states a year as its first day."""
    first_day = _date(page.get(path))
    return first_day.year if first_day else None


def _coordinate(value: Any) -> float | None:
    number = json_number(value)
    return None if number is None else float(number)


def _covered_parking(page: Node) -> tuple[CoveredParking, ...] | None:
    """The garage can be stated without its area. The page has no such statement about a carport."""
    has_garage = yes_or_no(page.get("stats.hasGarage"))
    garage, carport = json_number(page.get("stats.garageArea")), json_number(page.get("stats.carportArea"))
    found = []
    if has_garage or garage:
        found.append(CoveredParking(kind=ParkingKind.GARAGE, area=garage))
    if carport:
        found.append(CoveredParking(kind=ParkingKind.CARPORT, area=carport))
    return tuple(found) or None


def _text(page: Node) -> str | None:
    names = ("headline", "subHeadline", "salesPresentationDescription", "salesPresentationOtherConditions")
    parts = [plain_text(page.get(name)) for name in names]
    return "\n\n".join(part for part in parts if part) or None


def _photos(page: Node) -> tuple[Photo, ...]:
    return photos(
        Photo(url=smaller(one.get("url")), caption=one.get("description") or None, is_floor_plan=is_plan)
        for name, is_plan in (("presentationMedia", False), ("floorPlanMedia", True))
        if page.get(name)
        for one in page.objects(name)
        if one.get("mediaType") in ("Billede", "Plantegning")
    )


# How to read each listing field, and the photos. The page shows the number that its data calls "bathrooms"
# as "Antal toiletter". So it counts the toilets, and the page does not state the number of bathrooms.
_FACTS: dict[str, Callable[[Node], object]] = {
    "photos": _photos,
    "price": lambda page: json_number(page.get("offer.cashPrice.amount")),
    "technical_price": lambda page: json_number(page.get("offer.technicalPrice.amount")),
    "owner_cost": lambda page: json_number(page.get("offer.ownerCostsTotalMonthlyAmount.amount")),
    "living_area": lambda page: json_number(page.get("stats.floorArea")),
    "plot_size": lambda page: json_number(page.get("stats.plotArea")),
    "rooms": lambda page: json_whole(page.get("stats.rooms")),
    "toilets": lambda page: json_whole(page.get("stats.bathrooms")),
    "floors": lambda page: json_whole(page.get("stats.floors")),
    "floor": lambda page: floor_in(_street(page) or ""),
    "has_lift": lambda page: yes_or_no(page.get("stats.hasElevator")),
    "build_year": lambda page: _year(page, "stats.yearBuilt"),
    "rebuilt_year": lambda page: _year(page, "stats.yearRenovated"),
    "energy_label": lambda page: energy_label(page.get("stats.energyLabel")),
    "latitude": lambda page: _coordinate(page.get("address.latitude")),
    "longitude": lambda page: _coordinate(page.get("address.longitude")),
    "posted": lambda page: _date(page.get("listingDate")),
    "covered_parking": _covered_parking,
}
