"""Reads the history of a home from the snapshots of its listings."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import NamedTuple

from boligradar.model import Home, Listing, ListingFields, Status


class Snapshot(NamedTuple):
    """What a listing said from this moment, until the next snapshot."""

    taken: datetime
    status: Status
    fields: ListingFields
    is_read: bool = True  # whether we had read the seller's page since the index's entry last changed


class Moment(NamedTuple):
    """What we knew about a home from this moment, until the next one."""

    since: datetime
    home: Home


def timeline(home: Home, snapshots: Mapping[int, Sequence[Snapshot]]) -> list[Moment]:
    """The home at each moment when one of its listings changed. `snapshots` has them by listing."""
    moments = []
    for since in sorted({one.taken for taken in snapshots.values() for one in taken}):
        listings = []
        for listing in home.listings:
            past = [one for one in snapshots.get(listing.id, ()) if one.taken <= since]
            if past:
                taken, status, fields, is_read = past[-1]
                then = {"status": status, "fields": fields, "is_read": is_read, "updated": taken}
                listings.append(listing.model_copy(update=then))
        moments.append(Moment(since, _with_listings(home, listings)))
    return moments


def _with_listings(home: Home, listings: Sequence[Listing]) -> Home:
    return Home(
        id=home.id,
        address=home.address,
        home_type=home.home_type,
        areas=home.areas,
        listings=tuple(listings),
    )


class PriceChange(NamedTuple):
    old: Decimal
    new: Decimal


def price_change(before: Home, after: Home) -> PriceChange | None:
    """The change of the asking price between two moments.

    Two sources can state different prices. When we only start to show the price of another source, nobody
    changed the price.
    """
    old, new = before.fields.price, after.fields.price
    if old is None or new is None or old == new:
        return None
    earlier = {listing.id: listing.fields.price for listing in before.listings}
    has_changed = any(
        listing.fields.price is not None and earlier.get(listing.id) not in (None, listing.fields.price)
        for listing in after.listings
    )
    return PriceChange(old, new) if has_changed else None


class PricePoint(NamedTuple):
    since: datetime
    price: Decimal | None
    status: Status
    source: str | None  # the source that states the price
    change: PriceChange | None  # None also when only the source of the price is another one


def price_history(moments: Sequence[Moment]) -> list[PricePoint]:
    """The first price that we saw, and each later change of price or status. The oldest comes first."""
    points: list[PricePoint] = []
    shown: Home | None = None
    for since, home in moments:
        price, status = home.fields.price, home.status
        if shown and (shown.fields.price, shown.status) == (price, status):
            continue
        listing = home.stated_by(lambda fields: fields.price)
        change = price_change(shown, home) if shown else None
        points.append(PricePoint(since, price, status, listing.source if listing else None, change))
        shown = home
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


def changes_between(before: Home, after: Home) -> list[Change]:
    """What happened to a home between two moments, as far as a buyer cares."""
    changes = []
    was_for_sale, is_for_sale = before.status is Status.FOR_SALE, after.status is Status.FOR_SALE
    if was_for_sale != is_for_sale:
        changes.append(Change(ChangeKind.BACK if is_for_sale else ChangeKind.GONE))
    if price := price_change(before, after):
        changes.append(Change(ChangeKind.PRICE, *price))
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
