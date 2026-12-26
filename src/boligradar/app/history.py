"""Reads the history of a home from its snapshots."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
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


def stated_since(snapshots: Sequence[Snapshot], name: str) -> datetime | None:
    """When we first read the value that the listing states now."""
    since = None
    latest = getattr(snapshots[-1].fields, name) if snapshots else None
    for snapshot in reversed(snapshots):
        if getattr(snapshot.fields, name) != latest:
            break
        since = snapshot.taken
    return since
