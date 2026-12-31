"""Stores what happened to homes, and what the user has seen of it."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import NamedTuple

from boligradar.app.storage.database import Database
from boligradar.app.storage.history import Change, ChangeKind
from boligradar.search.search import Search


def store_changes(db: sqlite3.Connection, home_id: int, at: datetime, changes: Sequence[Change]) -> None:
    """Store the changes of one run, inside its transaction.

    A run calls this again for a home when it reads the home's page. A change that is stored already keeps its
    id, so the user does not see it twice. One that no longer holds goes away.
    """
    known = {
        _change(row): row["id"]
        for row in db.execute("SELECT * FROM events WHERE home_id = ? AND at = ?", (home_id, at.isoformat()))
    }
    for change, event_id in known.items():
        if change not in changes:
            db.execute("DELETE FROM events WHERE id = ?", (event_id,))
    for change in changes:
        if change not in known:
            add_change(db, home_id, at, change)


def add_change(db: sqlite3.Connection, home_id: int, at: datetime, change: Change) -> None:
    """Store one more change, next to those of the run."""
    prices = [None if price is None else str(price) for price in (change.old_price, change.new_price)]
    db.execute(
        "INSERT INTO events (home_id, at, kind, old_price, new_price) VALUES (?, ?, ?, ?, ?)",
        (home_id, at.isoformat(), change.kind, *prices),
    )


class Visit(NamedTuple):
    """What the user had seen of a search."""

    last_event: int
    search: Search  # the search as it was then


class EventStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def since(self, event_id: int) -> dict[int, list[Change]]:
        """The changes after this event, by home and from old to new.

        A home that is the same as an earlier one was not new.
        """
        changes = defaultdict(list)
        with self._database.connect() as db:
            for row in db.execute(
                """SELECT events.*, coalesce(same_as, homes.id) AS first_id
                FROM events JOIN homes ON homes.id = home_id
                WHERE events.id > ? AND (same_as IS NULL OR kind != ?) ORDER BY events.id""",
                (event_id, ChangeKind.NEW),
            ):
                changes[row["first_id"]].append(_change(row))
        return dict(changes)

    def visit(self, search_id: int) -> Visit | None:
        with self._database.connect() as db:
            row = db.execute(
                "SELECT last_event, search FROM visits WHERE search_id = ?", (search_id,)
            ).fetchone()
        return Visit(row["last_event"], Search.model_validate_json(row["search"])) if row else None

    def store_visit(self, search_id: int, search: Search) -> None:
        """The user has now seen all changes for this search."""
        with self._database.connect() as db:
            db.execute(
                """INSERT OR REPLACE INTO visits (search_id, last_event, search)
                VALUES (?, (SELECT coalesce(max(id), 0) FROM events), ?)""",
                (search_id, search.model_dump_json()),
            )


def _change(row: sqlite3.Row) -> Change:
    old, new = (None if row[name] is None else Decimal(row[name]) for name in ("old_price", "new_price"))
    return Change(ChangeKind(row["kind"]), old, new)
