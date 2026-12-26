"""Reads the history of a home from its snapshots."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import NamedTuple

from boligradar.model import ListingFields, Status


class Snapshot(NamedTuple):
    """What a listing said from this moment, until the next snapshot."""

    taken: datetime
    status: Status
    fields: ListingFields


class PricePoint(NamedTuple):
    since: datetime
    price: Decimal | None
    status: Status


def price_history(snapshots: Sequence[Snapshot]) -> list[PricePoint]:
    """The first price that we saw, and each later change of price or status. The oldest comes first."""
    points: list[PricePoint] = []
    for taken, status, fields in snapshots:
        if not points or (points[-1].price, points[-1].status) != (fields.price, status):
            points.append(PricePoint(taken, fields.price, status))
    return points


def stated_since(snapshots: Sequence[Snapshot], read: Callable[[ListingFields], object]) -> datetime | None:
    """When we first read the value that the listing states now."""
    since = None
    latest = read(snapshots[-1].fields) if snapshots else None
    for snapshot in reversed(snapshots):
        if read(snapshot.fields) != latest:
            break
        since = snapshot.taken
    return since


class ChangeKind(StrEnum):
    NEW = "new"
    PRICE = "price"
    BACK = "back"  # for sale again
    GONE = "gone"  # sold, or no longer in the source


class Change(NamedTuple):
    kind: ChangeKind
    old_price: Decimal | None = None
    new_price: Decimal | None = None


def changes_between(before: Snapshot, after: Snapshot) -> list[Change]:
    """What happened to a home between two snapshots, as far as a buyer cares."""
    changes = []
    was_for_sale, is_for_sale = before.status is Status.FOR_SALE, after.status is Status.FOR_SALE
    if was_for_sale != is_for_sale:
        changes.append(Change(ChangeKind.BACK if is_for_sale else ChangeKind.GONE))
    old, new = before.fields.price, after.fields.price
    if old is not None and new is not None and old != new:
        changes.append(Change(ChangeKind.PRICE, old, new))
    return changes


def sum_up(changes: Sequence[Change]) -> list[Change]:
    """The changes since a visit as the user should see them, from the oldest to the newest.

    A home that came and went since then has nothing to show. A price that is back at its old value did not
    change.
    """
    kinds = [change.kind for change in changes]
    is_new = ChangeKind.NEW in kinds
    moves = [kind for kind in kinds if kind in (ChangeKind.GONE, ChangeKind.BACK)]
    if moves and moves[-1] is ChangeKind.GONE:
        return [] if is_new else [Change(ChangeKind.GONE)]
    if is_new:
        return [Change(ChangeKind.NEW)]
    shown = [Change(ChangeKind.BACK)] if moves else []
    prices = [change for change in changes if change.kind is ChangeKind.PRICE]
    if prices and prices[0].old_price != prices[-1].new_price:
        shown.append(Change(ChangeKind.PRICE, prices[0].old_price, prices[-1].new_price))
    return shown
