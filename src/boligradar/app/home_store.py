"""Stores homes, their listings, and what each listing said over time."""

from __future__ import annotations

import sqlite3
import threading
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from itertools import groupby
from operator import itemgetter

from pydantic import TypeAdapter

from boligradar.app.database import Database
from boligradar.app.event_store import store_changes
from boligradar.app.history import Change, ChangeKind, Snapshot, changes_between, timeline
from boligradar.model import (
    Address,
    AddressLookup,
    Area,
    Home,
    HomeType,
    Listing,
    ListingDetails,
    ListingFields,
    ListingId,
    ListingRef,
    Problem,
    RegisteredAddress,
    Status,
)

_PROBLEMS = TypeAdapter(tuple[Problem, ...])
_NOTHING = ListingFields()

_SELECT = """
    SELECT homes.id AS home_id, homes.street, homes.postcode, homes.city, homes.home_type,
           listings.id, listings.source, listings.url, listings.own, listings.agent, listings.status,
           listings.fields, listings.text, listings.has_details, listings.problems, listings.first_seen,
           listings.updated,
           (SELECT group_concat(area) FROM listing_areas WHERE listing_id = listings.id) AS areas,
           lookup.looked_up, lookup.register_id, lookup.municipality, lookup.latitude, lookup.longitude
    FROM homes JOIN listings ON listings.home_id = homes.id
    -- An answer about an earlier address of the home does not count.
    LEFT JOIN address_lookups AS lookup ON lookup.home_id = homes.id AND lookup.street = homes.street
        AND lookup.postcode = homes.postcode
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
                    self._cached = _homes(db.execute(f"{_SELECT} ORDER BY homes.id, listings.id").fetchall())
            return self._cached

    def get(self, home_id: int) -> Home | None:
        with self._database.connect() as db:
            return _get(db, home_id)

    def snapshots(self, home_id: int) -> dict[int, list[Snapshot]]:
        """What each listing of this home said over time, by listing. The oldest comes first."""
        with self._database.connect() as db:
            return _snapshots(db, home_id)

    def save_ref(self, ref: ListingRef, area: Area, at: datetime, *, is_first_run: bool = False) -> None:
        """Store what a result list says about a home. A home that was sold before we knew it is left out.

        In the first run for an area all homes are new to us, but not to the market, so none is a change.
        """
        with self._database.connect() as db:
            known = _find(db, _id_of(ref))
            if known is None and ref.status is Status.SOLD:
                return
            is_new_home = False
            if known:
                listing_id, home_id = int(known["id"]), int(known["home_id"])
                self._update(db, known, ref)
            else:
                # Another entry with the same seller's listing is about the same home.
                sellers = _find(db, ref.seller_listing) if ref.seller_listing else None
                is_new_home = sellers is None
                home_id = int(sellers["home_id"]) if sellers else _add_home(db, ref)
                listing_id = _add_listing(
                    db, home_id, _id_of(ref), ref.url, ref.agent, at, ref.own, ref.status, ref.fields
                )
            db.execute(
                "INSERT OR IGNORE INTO listing_areas (area, listing_id) VALUES (?, ?)",
                (str(area), listing_id),
            )
            _record(db, home_id, at)
            if is_new_home and not is_first_run:
                store_changes(db, home_id, at, [Change(ChangeKind.NEW)])

    def _update(self, db: sqlite3.Connection, known: sqlite3.Row, ref: ListingRef) -> None:
        listing_id, home_id = known["id"], known["home_id"]
        db.execute(
            "UPDATE homes SET street = ?, postcode = ?, city = ?, home_type = ? WHERE id = ?",
            (*_place(ref), home_id),
        )
        db.execute(
            "UPDATE listings SET url = ?, own = ?, agent = ?, status = ? WHERE id = ?",
            (ref.url, ref.own, ref.agent, ref.status, listing_id),
        )
        is_changed = ListingFields.model_validate_json(known["list_fields"]) != ref.fields
        if is_changed:
            fields = ref.fields.completed_by(ListingFields.model_validate_json(known["fields"]))
            db.execute(
                "UPDATE listings SET fields = ?, list_fields = ? WHERE id = ?",
                (fields.model_dump_json(), ref.fields.model_dump_json(), listing_id),
            )
        if is_changed or (ref.status is Status.FOR_SALE and known["status"] != Status.FOR_SALE):
            # The seller's page can be another listing of this home. It must be read again too.
            db.execute("UPDATE listings SET has_details = 0 WHERE home_id = ?", (home_id,))

    def to_read(self, refs: Iterable[ListingRef], reader_version: int) -> list[ListingRef]:
        """The homes for sale whose seller's page we must read.

        We have not read it since the home's entry in the result list changed, or an older reader could not
        read a part of it.
        """
        with self._database.connect() as db:
            done = {
                ListingId(source=row["source"], external_id=row["external_id"])
                for row in db.execute(
                    """SELECT source, external_id FROM listings
                    WHERE has_details AND (problems = '[]' OR reader_version >= ?)""",
                    (reader_version,),
                )
            }
        return [
            ref
            for ref in refs
            if ref.seller_listing and ref.status is Status.FOR_SALE and ref.seller_listing not in done
        ]

    def save_details(
        self, ref: ListingRef, details: ListingDetails, reader_version: int, at: datetime
    ) -> None:
        """Store what the seller's page about this home states, as the listing of the seller.

        A fact in a part that we could not read keeps its earlier value.
        """
        if ref.seller_listing is None:
            raise ValueError(f"we do not know the seller's listing of {ref.external_id}")
        with self._database.connect() as db:
            known = _find(db, ref.seller_listing)
            if known is None:
                entry = _find(db, _id_of(ref))
                assert entry is not None
                seller = ref.seller_listing
                _add_listing(
                    db, entry["home_id"], seller, details.url or ref.url, seller.source, at, own=True
                )
                known = _find(db, ref.seller_listing)
                assert known is not None
            earlier = ListingFields.model_validate_json(known["fields"])
            kept = {name: getattr(earlier, name) for name in details.unreadable - {"text"}}
            in_list = ListingFields.model_validate_json(known["list_fields"])
            fields = details.fields.completed_by(in_list).completed_by(ListingFields(**kept))
            text = known["text"] if "text" in details.unreadable else details.text
            status = known["status"]
            if details.is_sold is not None:
                status = Status.SOLD if details.is_sold else Status.FOR_SALE
            db.execute(
                """UPDATE listings SET url = ?, status = ?, fields = ?, text = ?, has_details = 1,
                                       problems = ?, reader_version = ?
                WHERE id = ?""",
                (
                    details.url or known["url"],
                    status,
                    fields.model_dump_json(),
                    text,
                    _PROBLEMS.dump_json(details.problems).decode(),
                    reader_version,
                    known["id"],
                ),
            )
            _record(db, known["home_id"], at)

    def changed_parts(self, refs: Iterable[ListingRef]) -> Counter[str]:
        """The parts that we could not read on the sellers' pages of these homes, with the number of homes."""
        with self._database.connect() as db:
            problems = {
                ListingId(source=row["source"], external_id=row["external_id"]): _PROBLEMS.validate_json(
                    row["problems"]
                )
                for row in db.execute(
                    """SELECT source, external_id, problems FROM listings
                    WHERE has_details AND problems != '[]'"""
                )
            }
        return Counter(
            problem.part
            for ref in refs
            if ref.seller_listing
            for problem in problems.get(ref.seller_listing, ())
        )

    def mark_gone(self, source: str, area: Area, seen: set[str], at: datetime) -> int:
        """Mark the listings for sale in this area that the source no longer shows.

        Returns how many homes no index shows any more.
        """
        with self._database.connect() as db:
            rows = db.execute(
                """SELECT id, home_id, external_id FROM listings JOIN listing_areas ON listing_id = id
                WHERE source = ? AND area = ? AND status = ?""",
                (source, str(area), Status.FOR_SALE),
            ).fetchall()
            gone = [row for row in rows if row["external_id"] not in seen]
            for row in gone:
                db.execute("UPDATE listings SET status = ? WHERE id = ?", (Status.GONE, row["id"]))
                _record(db, row["home_id"], at)
            homes = [_get(db, home_id) for home_id in {row["home_id"] for row in gone}]
        return sum(home is not None and home.status is Status.GONE for home in homes)


def _id_of(ref: ListingRef) -> ListingId:
    return ListingId(source=ref.source, external_id=ref.external_id)


def _find(db: sqlite3.Connection, listing: ListingId) -> sqlite3.Row | None:
    row: sqlite3.Row | None = db.execute(
        "SELECT * FROM listings WHERE source = ? AND external_id = ?", (listing.source, listing.external_id)
    ).fetchone()
    return row


def _add_home(db: sqlite3.Connection, ref: ListingRef) -> int:
    home_id = db.execute(
        "INSERT INTO homes (street, postcode, city, home_type) VALUES (?, ?, ?, ?)", _place(ref)
    ).lastrowid
    assert home_id is not None
    return home_id


def _add_listing(
    db: sqlite3.Connection,
    home_id: int,
    listing: ListingId,
    url: str,
    agent: str | None,
    at: datetime,
    own: bool,
    status: Status = Status.FOR_SALE,
    fields: ListingFields = _NOTHING,
) -> int:
    """`fields` are those of a result list. A listing that we know from its page only has none."""
    stated = fields.model_dump_json()
    listing_id = db.execute(
        """INSERT INTO listings (home_id, source, external_id, url, own, agent, status, fields, list_fields,
                                 first_seen, updated)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            home_id,
            listing.source,
            listing.external_id,
            url,
            own,
            agent,
            status,
            stated,
            stated,
            at.isoformat(),
            at.isoformat(),
        ),
    ).lastrowid
    assert listing_id is not None
    return listing_id


def _record(db: sqlite3.Connection, home_id: int, at: datetime) -> None:
    """Store what the listings of a home say now, and what changed for a buyer since the run before this one.

    One run can first read the result list and then the seller's page. That gives one change.
    """
    listings = db.execute(
        "SELECT id, status, fields, has_details AS is_read FROM listings WHERE home_id = ?", (home_id,)
    ).fetchall()
    changed = [listing["id"] for listing in listings if _take_snapshot(db, listing, at)]
    if not changed:
        return
    home = _get(db, home_id)
    assert home is not None
    moments = timeline(home, _snapshots(db, home_id))
    before = [moment for moment in moments if moment.since < at]
    if before:
        store_changes(db, home_id, at, changes_between(before[-1].home, home))
    elif home.status is not Status.FOR_SALE:
        # The seller's page says that a new home is sold already, so it is no news.
        store_changes(db, home_id, at, [])


def _take_snapshot(db: sqlite3.Connection, listing: sqlite3.Row, at: datetime) -> bool:
    """Store what the listing says now, if that differs from what it said before this run.

    Returns whether its snapshots changed.
    """
    columns = itemgetter("status", "fields", "is_read")
    last, before = [
        *db.execute(
            "SELECT * FROM snapshots WHERE listing_id = ? ORDER BY id DESC LIMIT 2", (listing["id"],)
        ).fetchall(),
        None,
        None,
    ][:2]
    if last and columns(last) == columns(listing):
        return False
    if last and last["taken"] == at.isoformat():
        db.execute("DELETE FROM snapshots WHERE id = ?", (last["id"],))
    else:
        before = last
    updated = at.isoformat()
    if before and columns(before) == columns(listing):
        updated = before["taken"]
    else:
        db.execute(
            "INSERT INTO snapshots (listing_id, taken, status, fields, is_read) VALUES (?, ?, ?, ?, ?)",
            (listing["id"], updated, *columns(listing)),
        )
    db.execute("UPDATE listings SET updated = ? WHERE id = ?", (updated, listing["id"]))
    return True


def _snapshots(db: sqlite3.Connection, home_id: int) -> dict[int, list[Snapshot]]:
    rows = db.execute(
        """SELECT listing_id, taken, snapshots.status, snapshots.fields, is_read FROM snapshots
        JOIN listings ON listings.id = listing_id WHERE home_id = ? ORDER BY listing_id, snapshots.id""",
        (home_id,),
    )
    return {key: [_snapshot(row) for row in group] for key, group in groupby(rows, itemgetter("listing_id"))}


def _snapshot(row: sqlite3.Row) -> Snapshot:
    return Snapshot(
        datetime.fromisoformat(row["taken"]),
        Status(row["status"]),
        ListingFields.model_validate_json(row["fields"]),
        bool(row["is_read"]),
    )


def _place(ref: ListingRef) -> tuple[str, str, str, HomeType]:
    return ref.address.street, ref.address.postcode, ref.address.city, ref.home_type


def _get(db: sqlite3.Connection, home_id: int) -> Home | None:
    rows = db.execute(f"{_SELECT} WHERE homes.id = ? ORDER BY listings.id", (home_id,)).fetchall()
    return _home(rows) if rows else None


def _homes(rows: Iterable[sqlite3.Row]) -> list[Home]:
    """One home for all rows with the same home. The rows are in the order of the homes."""
    return [_home(list(group)) for _, group in groupby(rows, itemgetter("home_id"))]


def _home(rows: Sequence[sqlite3.Row]) -> Home:
    first = rows[0]
    return Home(
        id=first["home_id"],
        address=Address(street=first["street"], postcode=first["postcode"], city=first["city"]),
        home_type=HomeType(first["home_type"]),
        areas=frozenset(area for row in rows for area in _areas(row)),
        listings=tuple(_listing(row) for row in rows),
        address_lookup=_address_lookup(first),
    )


def _address_lookup(row: sqlite3.Row) -> AddressLookup | None:
    if row["looked_up"] is None:
        return None
    found = None
    if row["register_id"] is not None:
        names = ("register_id", "municipality", "latitude", "longitude")
        found = RegisteredAddress(**{name: row[name] for name in names})
    return AddressLookup(looked_up=datetime.fromisoformat(row["looked_up"]), found=found)


def _areas(row: sqlite3.Row) -> list[Area]:
    return [Area.parse(area) for area in (row["areas"] or "").split(",") if area]


def _listing(row: sqlite3.Row) -> Listing:
    problems = _PROBLEMS.validate_json(row["problems"])
    return Listing(
        id=row["id"],
        source=row["source"],
        url=row["url"],
        own=bool(row["own"]),
        in_index=bool(row["areas"]),
        agent=row["agent"],
        status=Status(row["status"]),
        fields=ListingFields.model_validate_json(row["fields"]),
        text=row["text"],
        is_read=bool(row["has_details"]),
        unreadable=frozenset(fact for problem in problems for fact in problem.facts),
        first_seen=datetime.fromisoformat(row["first_seen"]),
        updated=datetime.fromisoformat(row["updated"]),
    )
