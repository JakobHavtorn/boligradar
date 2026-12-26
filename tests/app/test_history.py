from datetime import UTC, datetime
from decimal import Decimal
from operator import attrgetter

import pytest

from boligradar.app.history import (
    Change,
    ChangeKind,
    Snapshot,
    changes_between,
    price_history,
    stated_since,
    sum_up,
)
from boligradar.model import ListingFields, Status


def snapshot(day, status=Status.FOR_SALE, **fields):
    return Snapshot(datetime(2026, 1, day, tzinfo=UTC), status, ListingFields(**fields))


def test_the_price_history_has_the_first_price_and_each_change():
    history = price_history(
        [
            snapshot(1, price=Decimal(3)),
            snapshot(2, price=Decimal(3), rooms=4),
            snapshot(3, price=Decimal(2)),
            snapshot(4, Status.GONE, price=Decimal(2)),
        ]
    )
    assert [(point.since.day, point.price, point.status) for point in history] == [
        (1, Decimal(3), Status.FOR_SALE),
        (3, Decimal(2), Status.FOR_SALE),
        (4, Decimal(2), Status.GONE),
    ]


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
        (snapshot(1, price=Decimal(3)), snapshot(2, price=Decimal(2)), [price(3, 2)]),
        (snapshot(1, price=Decimal(3)), snapshot(2, price=Decimal(3), rooms=4), []),
        (snapshot(1), snapshot(2, price=Decimal(3)), []),
        (snapshot(1), snapshot(2, Status.SOLD), [GONE]),
        (snapshot(1, Status.GONE), snapshot(2, Status.SOLD), []),
        (snapshot(1, Status.GONE, price=Decimal(3)), snapshot(2, price=Decimal(2)), [BACK, price(3, 2)]),
    ],
)
def test_changes_between_snapshots(before, after, changes):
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
