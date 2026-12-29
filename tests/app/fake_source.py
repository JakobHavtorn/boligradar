from datetime import date
from decimal import Decimal

from boligradar.model import (
    Address,
    Area,
    AreaKind,
    HomeType,
    ListingDetails,
    ListingFields,
    ListingId,
    ListingRef,
    UnreadableEntry,
)
from boligradar.sources.base import TermsCheck

AREA = Area(kind=AreaKind.POSTCODE, code="8000")


def listing(number, own=True, price=3_000_000, seller=None, **changes):
    """An entry of the fake index. `seller` names another source that has the home's page."""
    source = "fake" if own and not seller else seller
    return ListingRef(
        source="fake",
        external_id=str(number),
        url=f"https://source.example/{number}",
        seller_listing=ListingId(source=source, external_id=str(number)) if source else None,
        agent=source,
        address=Address(street=f"Prøvevej {number}", postcode="8000", city="Aarhus C"),
        home_type=HomeType.HOUSE,
        fields=ListingFields(price=Decimal(price), living_area=Decimal(120)),
    ).model_copy(update=changes)


class FakeSource:
    """A source whose homes a test can change. An exception in place of a home or a page is raised."""

    name = "fake"
    terms = TermsCheck(date(2026, 1, 1), "invented")
    reader_version = 1

    def __init__(self, *homes):
        self.homes = list(homes)
        self.pages = {}
        self.fetched = []

    def search(self, area, home_types):
        for home in self.homes:
            if isinstance(home, Exception):
                raise home
            if isinstance(home, UnreadableEntry) or home.home_type in home_types:
                yield home

    def read(self, ref):
        self.fetched.append(ref.external_id)
        page = self.pages.get(ref.external_id, ListingDetails(fields=ListingFields(owner_cost=Decimal(2500))))
        if isinstance(page, Exception):
            raise page
        return page


class FakeAgent:
    """An agent whose site has pages, but no index. A test can change a page, or take it away with None."""

    name = "chain"
    terms = TermsCheck(date(2026, 1, 1), "invented")
    reader_version = 1

    def __init__(self, **pages):
        self.pages = pages
        self.asked = []

    def read(self, ref):
        self.asked.append(ref.external_id)
        page = self.pages.get(f"home_{ref.external_id}", self.page())
        if isinstance(page, Exception):
            raise page
        return page

    @staticmethod
    def page(price=3_000_000, is_sold=False, **fields):
        fields = {"price": Decimal(price), "living_area": Decimal(120), "owner_cost": Decimal(1900)} | fields
        return ListingDetails(
            fields=ListingFields(**fields), url="https://chain.example/a", is_sold=is_sold, text="Et hus."
        )


class FakeFinder(FakeAgent):
    """An agent whose site lists its homes by address. `at` has the agent's own numbers, by street."""

    name = "finder"

    def __init__(self, at, **pages):
        super().__init__(**pages)
        self.at = at
        self.looked_for = []
        self.read_cases = []
        self.urls = []  # the known address of each page

    def cases_at(self, address):
        self.looked_for.append(address.street)
        if isinstance(self.at, Exception):
            raise self.at
        return self.at.get(address.street, [])

    def read(self, ref):
        case = ref.seller_listing.external_id
        self.read_cases.append(case)
        self.urls.append(ref.seller_url)
        page = self.pages.get(f"case_{case}", self.page())
        if isinstance(page, Exception):
            raise page
        return page
