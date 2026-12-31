from datetime import UTC, datetime
from decimal import Decimal
from operator import attrgetter

import pytest
from tests.homes import stated

from boligradar.app.storage.history import (
    Change,
    ChangeKind,
    Moment,
    PriceChange,
    Snapshot,
    changes_between,
    price_history,
    stated_since,
    sum_up,
    timeline,
)
from boligradar.model import Address, Home, HomeType, ListingFields, Status

INDEX, PAGE = {"number": 1, "own": False, "is_read": False}, {"number": 2, "in_index": False}


def snapshot(day, status=Status.FOR_SALE, is_read=True, **fields):
    return Snapshot(datetime(2026, 1, day, tzinfo=UTC), status, ListingFields(**fields), is_read)


def home(*listings):
    address = Address(street="Prøvevej 1", postcode="8000", city="Aarhus C")
    return Home(id=1, address=address, home_type=HomeType.HOUSE, areas=frozenset(), listings=listings)


def alone(status=Status.FOR_SALE, **fields):
    """A home with one listing."""
    return home(stated(status=status, **fields))


def both(index, page, **changes):
    """A home with these prices in the index and on the seller's page."""
    return home(stated(**INDEX, price=Decimal(index)), stated(**PAGE | changes, price=Decimal(page)))


def test_the_price_history_has_the_first_price_and_each_change():
    history = price_history(
        [
            Moment(datetime(2026, 1, day, tzinfo=UTC), one)
            for day, one in [
                (1, alone(price=Decimal(3))),
                (2, alone(price=Decimal(3), rooms=4)),
                (3, alone(price=Decimal(2))),
                (4, alone(Status.GONE, price=Decimal(2))),
            ]
        ]
    )
    assert [(point.since.day, point.price, point.status, point.change) for point in history] == [
        (1, Decimal(3), Status.FOR_SALE, None),
        (3, Decimal(2), Status.FOR_SALE, PriceChange(Decimal(3), Decimal(2))),
        (4, Decimal(2), Status.GONE, None),
    ]


def test_a_timeline_shows_what_counted_at_each_moment():
    now = both(2, 2)
    snapshots = {
        1: [snapshot(1, is_read=False, price=Decimal(4)), snapshot(3, is_read=False, price=Decimal(2))],
        2: [
            snapshot(2, price=Decimal(5)),
            snapshot(3, is_read=False, price=Decimal(5)),
            snapshot(4, price=Decimal(2)),
        ],
    }
    moments = timeline(now, snapshots)
    assert [(since.day, one.fields.price) for since, one in moments] == [
        (day, Decimal(price)) for day, price in [(1, 4), (2, 5), (3, 2), (4, 2)]
    ]
    history = price_history(moments)
    assert [(point.since.day, point.source) for point in history] == [
        (1, "source 1"),
        (2, "source 2"),
        (3, "source 1"),
    ]
    assert [point.change for point in history] == [None, None, PriceChange(Decimal(5), Decimal(2))]


def test_a_value_is_as_old_as_its_last_change():
    snapshots = [snapshot(1, rooms=4), snapshot(2, rooms=5), snapshot(3, rooms=5, floors=1)]
    assert [stated_since(snapshots, attrgetter(name)).day for name in ("rooms", "floors")] == [2, 3]
    assert stated_since([], attrgetter("rooms")) is None


NEW, BACK, GONE = Change(ChangeKind.NEW), Change(ChangeKind.BACK), Change(ChangeKind.GONE)


def price(old, new):
    return Change(ChangeKind.PRICE, Decimal(old), Decimal(new))


@pytest.mark.parametrize(
    ("before", "after", "changes"),
    [
        (alone(price=Decimal(3)), alone(price=Decimal(2)), [price(3, 2)]),
        (alone(price=Decimal(3)), alone(price=Decimal(3), rooms=4), []),
        (alone(), alone(price=Decimal(3)), []),
        (alone(), alone(Status.SOLD), [GONE]),
        (alone(Status.GONE), alone(Status.SOLD), []),
        (alone(Status.GONE, price=Decimal(3)), alone(price=Decimal(2)), [BACK, price(3, 2)]),
        # The seller's page is new to us, and has another price than the index.
        (home(stated(**INDEX, price=Decimal(3))), both(3, 4), []),
        (home(stated(**INDEX, price=Decimal(3))), both(2, 2), [price(3, 2)]),
        (both(3, 4), both(2, 2), [price(4, 2)]),
        (both(3, 4), both(2, 4), []),
        # We cannot read the page after the index changed, and then we can.
        (both(3, 3), both(2, 3, is_read=False), [price(3, 2)]),
        (both(2, 3, is_read=False), both(2, 2), []),
        (both(3, 4), both(3, 4, is_read=False), []),
        # The seller's page alone says that the home is sold.
        (both(3, 3), both(3, 3, status=Status.SOLD), [GONE]),
    ],
)
def test_changes_between_two_moments(before, after, changes):
    assert changes_between(before, after) == changes


@pytest.mark.parametrize(
    ("changes", "shown"),
    [
        ([NEW, price(3, 2)], [NEW]),
        ([NEW, GONE], []),
        ([price(4, 3), GONE], [GONE]),
        ([GONE, BACK], [BACK]),
        ([price(4, 3), price(3, 2)], [price(4, 2)]),
        ([price(4, 3), price(3, 4)], []),
        ([GONE, BACK, price(4, 3)], [BACK, price(4, 3)]),
    ],
)
def test_the_changes_since_a_visit_become_what_the_user_needs(changes, shown):
    assert sum_up(changes) == shown
