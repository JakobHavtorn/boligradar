from datetime import date
from decimal import Decimal

from boligradar.model import (
    Address,
    Area,
    AreaKind,
    HomeType,
    ListingDetails,
    ListingFields,
    ListingRef,
)
from boligradar.sources.base import TermsCheck

AREA = Area(kind=AreaKind.POSTCODE, code="8000")


def listing(number, own=True, price=3_000_000, **changes):
    return ListingRef(
        source="fake",
        external_id=str(number),
        url=f"https://source.example/{number}",
        own=own,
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
            yield home

    def fetch(self, ref):
        self.fetched.append(ref.external_id)
        page = self.pages.get(ref.external_id, ListingDetails(fields=ListingFields(owner_cost=Decimal(2500))))
        if isinstance(page, Exception):
            raise page
        return page
