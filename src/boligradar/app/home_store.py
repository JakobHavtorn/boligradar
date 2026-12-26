"""Stores homes, their listings, and what each listing said over time."""

from __future__ import annotations

import sqlite3
import threading
from collections import Counter
from collections.abc import Iterable
from datetime import UTC, datetime

from pydantic import TypeAdapter

from boligradar.app.database import Database
from boligradar.app.event_store import store_changes
from boligradar.app.history import Change, ChangeKind, Snapshot, changes_between
from boligradar.model import (
    Address,
    Area,
    Home,
    HomeType,
    ListingDetails,
    ListingFields,
    ListingRef,
    Problem,
    Status,
)

_PROBLEMS = TypeAdapter(tuple[Problem, ...])

_SELECT = """
    SELECT homes.id, homes.street, homes.postcode, homes.city, homes.home_type, listings.source, listings.url,
           listings.own, listings.agent, listings.status, listings.fields, listings.text,
           listings.has_details, listings.problems, listings.first_seen, listings.updated,
           (SELECT group_concat(area) FROM listing_areas WHERE listing_id = listings.id) AS areas
    FROM homes JOIN listings ON listings.home_id = homes.id
"""


def now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


class HomeStore:
    def __init__(self, database: Database) -> None:
        self._database = database
        self._watch = database.watch()
        self._lock = threading.Lock()
        self._cached: list[Home] = []

    def all(self) -> list[Home]:
        """All homes. It reads them again only after a change, also one by another process."""
        with self._lock:
            if self._watch.has_changed():
                with self._database.connect() as db:
                    self._cached = [_home(row) for row in db.execute(f"{_SELECT} ORDER BY homes.id")]
            return self._cached

    def get(self, home_id: int) -> Home | None:
        with self._database.connect() as db:
            row = db.execute(f"{_SELECT} WHERE homes.id = ?", (home_id,)).fetchone()
        return _home(row) if row else None

    def snapshots(self, home_id: int) -> list[Snapshot]:
        """What the listing of this home said over time. The oldest comes first."""
        with self._database.connect() as db:
            rows = db.execute(
                """SELECT taken, snapshots.status, snapshots.fields FROM snapshots
                JOIN listings ON listings.id = listing_id WHERE home_id = ? ORDER BY snapshots.id""",
                (home_id,),
            ).fetchall()
        return [_snapshot(row) for row in rows]

    def save_ref(self, ref: ListingRef, area: Area, at: datetime, *, is_first_run: bool = False) -> None:
        """Store what a result list says about a home. A home that was sold before we knew it is left out.

        In the first run for an area all homes are new to us, but not to the market, so none is a change.
        """
        with self._database.connect() as db:
            known = db.execute(
                "SELECT * FROM listings WHERE source = ? AND external_id = ?", (ref.source, ref.external_id)
            ).fetchone()
            if known is None and ref.status is Status.SOLD:
                return
            listing_id = self._update(db, known, ref, at) if known else self._add(db, ref, at, is_first_run)
            db.execute(
                "INSERT OR IGNORE INTO listing_areas (area, listing_id) VALUES (?, ?)",
                (str(area), listing_id),
            )

    def _add(self, db: sqlite3.Connection, ref: ListingRef, at: datetime, is_first_run: bool) -> int:
        home_id = db.execute(
            "INSERT INTO homes (street, postcode, city, home_type) VALUES (?, ?, ?, ?)", _place(ref)
        ).lastrowid
        fields = ref.fields.model_dump_json()
        listing_id = db.execute(
            """INSERT INTO listings (home_id, source, external_id, url, own, agent, status, fields,
                                     list_fields, first_seen, updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                home_id,
                ref.source,
                ref.external_id,
                ref.url,
                ref.own,
                ref.agent,
                ref.status,
                fields,
                fields,
                at.isoformat(),
                at.isoformat(),
            ),
        ).lastrowid
        assert home_id is not None
        assert listing_id is not None
        _take_snapshot(db, listing_id, at)
        if not is_first_run:
            store_changes(db, home_id, at, [Change(ChangeKind.NEW)])
        return listing_id

    def _update(self, db: sqlite3.Connection, known: sqlite3.Row, ref: ListingRef, at: datetime) -> int:
        listing_id = int(known["id"])
        db.execute(
            "UPDATE homes SET street = ?, postcode = ?, city = ?, home_type = ? WHERE id = ?",
            (*_place(ref), known["home_id"]),
        )
        db.execute(
            "UPDATE listings SET url = ?, own = ?, agent = ? WHERE id = ?",
            (ref.url, ref.own, ref.agent, listing_id),
        )
        if ListingFields.model_validate_json(known["list_fields"]) != ref.fields:
            fields = ref.fields.completed_by(ListingFields.model_validate_json(known["fields"]))
            db.execute(
                "UPDATE listings SET fields = ?, list_fields = ?, has_details = 0 WHERE id = ?",
                (fields.model_dump_json(), ref.fields.model_dump_json(), listing_id),
            )
        db.execute("UPDATE listings SET status = ? WHERE id = ?", (ref.status, listing_id))
        _take_snapshot(db, listing_id, at)
        return listing_id

    def to_read(self, refs: Iterable[ListingRef], reader_version: int) -> list[ListingRef]:
        """The listings whose own page we must read.

        We have not read it since its entry in the result list changed, or an older reader could not read a
        part of it.
        """
        with self._database.connect() as db:
            waiting = {
                (row["source"], row["external_id"])
                for row in db.execute(
                    """SELECT source, external_id FROM listings WHERE own AND status = ?
                    AND (NOT has_details OR (problems != '[]' AND reader_version < ?))""",
                    (Status.FOR_SALE, reader_version),
                )
            }
        return [ref for ref in refs if (ref.source, ref.external_id) in waiting]

    def save_details(
        self, ref: ListingRef, details: ListingDetails, reader_version: int, at: datetime
    ) -> None:
        """Store what the page states. A fact in a part that we could not read keeps its earlier value."""
        with self._database.connect() as db:
            known = db.execute(
                "SELECT id, fields, text FROM listings WHERE source = ? AND external_id = ?",
                (ref.source, ref.external_id),
            ).fetchone()
            earlier = ListingFields.model_validate_json(known["fields"])
            kept = {name: getattr(earlier, name) for name in details.unreadable - {"text"}}
            fields = details.fields.completed_by(ref.fields).completed_by(ListingFields(**kept))
            text = known["text"] if "text" in details.unreadable else details.text
            db.execute(
                """UPDATE listings SET fields = ?, text = ?, has_details = 1, problems = ?, reader_version = ?
                WHERE id = ?""",
                (
                    fields.model_dump_json(),
                    text,
                    _PROBLEMS.dump_json(details.problems).decode(),
                    reader_version,
                    known["id"],
                ),
            )
            _take_snapshot(db, known["id"], at)

    def changed_parts(self, refs: Iterable[ListingRef]) -> Counter[str]:
        """The parts that we could not read on the pages of these listings, with the number of homes."""
        with self._database.connect() as db:
            problems = {
                (row["source"], row["external_id"]): _PROBLEMS.validate_json(row["problems"])
                for row in db.execute(
                    """SELECT source, external_id, problems FROM listings
                    WHERE has_details AND problems != '[]'"""
                )
            }
        return Counter(
            problem.part for ref in refs for problem in problems.get((ref.source, ref.external_id), ())
        )

    def mark_gone(self, source: str, area: Area, seen: set[str], at: datetime) -> int:
        """Mark the homes for sale in this area that the source no longer shows. Returns how many."""
        with self._database.connect() as db:
            rows = db.execute(
                """SELECT id, external_id FROM listings JOIN listing_areas ON listing_id = id
                WHERE source = ? AND area = ? AND status = ?""",
                (source, str(area), Status.FOR_SALE),
            ).fetchall()
            gone = [row["id"] for row in rows if row["external_id"] not in seen]
            for listing_id in gone:
                db.execute("UPDATE listings SET status = ? WHERE id = ?", (Status.GONE, listing_id))
                _take_snapshot(db, listing_id, at)
        return len(gone)


def _take_snapshot(db: sqlite3.Connection, listing_id: int, at: datetime) -> None:
    """Store what the listing says now, if that differs from its last snapshot, and what changed for a buyer.

    One run can first read the result list and then the listing's page. That gives one snapshot.
    """
    listing = db.execute(
        "SELECT home_id, status, fields FROM listings WHERE id = ?", (listing_id,)
    ).fetchone()
    snapshots = db.execute(
        "SELECT id, taken, status, fields FROM snapshots WHERE listing_id = ? ORDER BY id DESC LIMIT 2",
        (listing_id,),
    ).fetchall()
    last = snapshots[0] if snapshots else None
    before = last
    if last and (last["status"], last["fields"]) == (listing["status"], listing["fields"]):
        return
    if last and last["taken"] == at.isoformat():
        before = snapshots[1] if len(snapshots) == 2 else None
        db.execute(
            "UPDATE snapshots SET status = ?, fields = ? WHERE id = ?",
            (listing["status"], listing["fields"], last["id"]),
        )
    else:
        db.execute(
            "INSERT INTO snapshots (listing_id, taken, status, fields) VALUES (?, ?, ?, ?)",
            (listing_id, at.isoformat(), listing["status"], listing["fields"]),
        )
    db.execute("UPDATE listings SET updated = ? WHERE id = ?", (at.isoformat(), listing_id))
    if before:
        now = Snapshot(at, Status(listing["status"]), ListingFields.model_validate_json(listing["fields"]))
        store_changes(db, listing["home_id"], at, changes_between(_snapshot(before), now))


def _snapshot(row: sqlite3.Row) -> Snapshot:
    return Snapshot(
        datetime.fromisoformat(row["taken"]),
        Status(row["status"]),
        ListingFields.model_validate_json(row["fields"]),
    )


def _place(ref: ListingRef) -> tuple[str, str, str, HomeType]:
    return ref.address.street, ref.address.postcode, ref.address.city, ref.home_type


def _home(row: sqlite3.Row) -> Home:
    problems = _PROBLEMS.validate_json(row["problems"])
    return Home(
        id=row["id"],
        address=Address(street=row["street"], postcode=row["postcode"], city=row["city"]),
        home_type=HomeType(row["home_type"]),
        status=Status(row["status"]),
        areas=frozenset(Area.parse(area) for area in (row["areas"] or "").split(",") if area),
        fields=ListingFields.model_validate_json(row["fields"]),
        source=row["source"],
        url=row["url"],
        own=bool(row["own"]),
        agent=row["agent"],
        text=row["text"],
        is_read=bool(row["has_details"]),
        unreadable=frozenset(fact for problem in problems for fact in problem.facts),
        first_seen=datetime.fromisoformat(row["first_seen"]),
        updated=datetime.fromisoformat(row["updated"]),
    )
