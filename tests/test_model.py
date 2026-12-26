"""Checks what a home shows when its listings differ."""

from decimal import Decimal

import pytest
from tests.homes import stated

from boligradar.model import Address, Home, HomeType, Status

SALE, SOLD, GONE = Status.FOR_SALE, Status.SOLD, Status.GONE


def home(*listings):
    address = Address(street="Prøvevej 1", postcode="8000", city="Aarhus C")
    return Home(id=1, address=address, home_type=HomeType.HOUSE, areas=frozenset(), listings=listings)


def index(number=1, **changes):
    return stated(number, **{"own": False, "is_read": False} | changes)


def page(**changes):
    return stated(9, **{"in_index": False} | changes)


def test_the_sellers_value_counts_first_and_then_the_newest_index():
    one = home(
        index(1, day=1, price=Decimal(1), rooms=1, floors=1),
        index(2, day=2, price=Decimal(2), rooms=2),
        page(day=1, price=Decimal(3)),
    )
    assert (one.fields.price, one.fields.rooms, one.fields.floors) == (Decimal(3), 2, 1)
    assert one.seller_listing.id == 9


def test_a_page_that_is_older_than_the_index_counts_last():
    one = home(index(price=Decimal(2)), page(is_read=False, price=Decimal(3), build_year=1937))
    assert (one.fields.price, one.fields.build_year, one.is_read) == (Decimal(2), 1937, False)


@pytest.mark.parametrize(
    ("listings", "status"),
    [
        ([index(), page()], SALE),
        ([index(status=GONE), page()], GONE),
        ([index(1, status=GONE), index(2), page()], SALE),
        ([index(1, status=GONE), index(2, status=GONE), page()], GONE),
        ([index(), page(status=SOLD)], SOLD),
        ([index(status=GONE), page(status=SOLD)], SOLD),
        ([index(status=SOLD), page()], SOLD),
        # The index showed the home again after we read "sold".
        ([index(), page(status=SOLD, is_read=False)], SALE),
    ],
)
def test_a_home_is_for_sale_while_an_index_shows_it_and_no_source_says_sold(listings, status):
    assert home(*listings).status is status
