"""Stores homes, their listings, and what each listing said over time."""

from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Collection, Iterable, Sequence
from datetime import UTC, datetime
from itertools import groupby
from operator import itemgetter

from pydantic import TypeAdapter

from boligradar.app.storage.database import Database
from boligradar.app.storage.event_store import store_changes
from boligradar.app.storage.history import Change, ChangeKind, Snapshot, changes_between, timeline
from boligradar.app.storage.photo_store import save_photos
from boligradar.documents import electrical_state_of
from boligradar.extraction.reading import PROMPT_VERSION, still_said, texts_of
from boligradar.facts import SCHEMA_VERSION
from boligradar.model import (
    Address,
    AddressLookup,
    Area,
    CitedFinding,
    Correction,
    Home,
    HomeDocument,
    HomeFacts,
    HomeReading,
    HomeType,
    Listing,
    ListingDetails,
    ListingFields,
    ListingId,
    ListingRef,
    Problem,
    RegisteredAddress,
    Shop,
    Status,
    Surroundings,
)

_PROBLEMS = TypeAdapter(tuple[Problem, ...])
_CORRECTIONS = TypeAdapter(dict[str, Correction])
_DOCUMENTS = TypeAdapter(tuple[HomeDocument, ...])
_PLACE = TypeAdapter(tuple[str, str, str, HomeType])
_NOTHING = ListingFields()

# The ids of all stored homes that are the same home as the one in the parameter, with that one.
MEMBERS = """(SELECT id FROM homes WHERE coalesce(same_as, id) =
    (SELECT coalesce(same_as, id) FROM homes WHERE id = ?))"""

# The first stored home stands for all homes that are the same. Its row comes first.
_SELECT = """
    SELECT coalesce(homes.same_as, homes.id) AS first_id, homes.id AS home_id,
           homes.street, homes.postcode, homes.city, homes.home_type,
           listings.id, listings.source, listings.url, listings.own, listings.agent, listings.status,
           listings.fields, listings.text, listings.has_details, listings.problems, listings.first_seen,
           listings.updated, listings.case_number,
           listings.misses, listings.first_miss, listings.missed_by,
           (SELECT group_concat(area) FROM listing_areas WHERE listing_id = listings.id) AS areas,
           (SELECT group_concat(other_id) FROM possible_duplicates WHERE home_id = homes.id) AS duplicates,
            (SELECT group_concat(iif(home_id = homes.id, other_id, home_id)) FROM kept_apart
             WHERE homes.id IN (home_id, other_id)) AS apart,
            (SELECT json_object('at', at, 'model', model, 'prompt_version', prompt_version,
                                'schema_version', schema_version, 'fingerprint', fingerprint,
                                'found', json(result))
             FROM home_readings WHERE home_id = homes.id ORDER BY id DESC LIMIT 1) AS home_reading,
           (SELECT json_group_object(fact, json_object('value', json(value), 'at', at))
            FROM fact_corrections WHERE home_id = homes.id) AS corrections,
           (SELECT json_group_array(json_object('id', id, 'kind', kind, 'name', name, 'added', added,
                'pages', pages, 'url', url, 'period_start', period_start, 'period_end', period_end,
                'part', part, 'reading',
                json((SELECT result FROM document_readings WHERE document_id = home_documents.id
                      ORDER BY id DESC LIMIT 1))))
             FROM home_documents WHERE home_id = homes.id) AS documents,
            (SELECT json_object('agent', agent, 'number', number, 'link', link, 'name', name,
                                'email', email, 'read', read_at)
             FROM shops WHERE shops.id = listings.shop_id) AS shop,
            lookup.looked_up, lookup.register_id, lookup.municipality, lookup.latitude, lookup.longitude,
           lookup.is_house_number,
           -- An answer about another address or point of the home does not count either.
           (SELECT json_group_object(register,
                json_object('looked_up', about.looked_up, 'found', json(answer)))
            FROM site_answers AS about WHERE about.home_id = homes.id
                AND about.street = homes.street AND about.postcode = homes.postcode
                AND about.latitude = lookup.latitude AND about.longitude = lookup.longitude) AS surroundings
    FROM homes JOIN listings ON listings.home_id = homes.id
    -- An answer about an earlier address of the home does not count.
    LEFT JOIN address_lookups AS lookup ON lookup.home_id = homes.id AND lookup.street = homes.street
        AND lookup.postcode = homes.postcode
"""
_ORDER = "ORDER BY first_id, homes.id, listings.id"


def now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


class HomeStore:
    def __init__(self, database: Database) -> None:
        self._database = database
        self._watch = database.watch()
        self._lock = threading.Lock()
        self._cached: list[Home] = []
        self._built: dict[int, tuple[list[sqlite3.Row], Home]] = {}  # each home with the rows it comes from

    def all(self) -> list[Home]:
        """All homes. It reads them again only after a change, also one by another process.

        While a collection writes, that is almost each time. So a home whose rows are the same stays the same
        object, because to build all homes costs far more than to compare their rows.
        """
        with self._lock:
            if self._watch.has_changed():
                with self._database.connect() as db:
                    rows = db.execute(f"{_SELECT} {_ORDER}").fetchall()
                self._built = {
                    home_id: self._build(home_id, list(group))
                    for home_id, group in groupby(rows, itemgetter("first_id"))
                }
                self._cached = [home for _, home in self._built.values()]
            return self._cached

    def _build(self, home_id: int, rows: list[sqlite3.Row]) -> tuple[list[sqlite3.Row], Home]:
        built = self._built.get(home_id)
        return built if built and built[0] == rows else (rows, _home(rows))

    def get(self, home_id: int) -> Home | None:
        """The home with this id, or the one that it is combined with."""
        with self._database.connect() as db:
            return read_home(db, home_id)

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
                "UPDATE listings SET place = ?, case_number = ? WHERE id = ?",
                (_PLACE.dump_json(_place(ref)).decode(), ref.case_number, listing_id),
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
        if known["place"] is not None and _PLACE.validate_json(known["place"]) != _place(ref):
            db.execute(
                "UPDATE homes SET street = ?, postcode = ?, city = ?, home_type = ? WHERE id = ?",
                (*_place(ref), home_id),
            )
        db.execute(
            "UPDATE listings SET url = ?, own = ?, agent = ?, status = ? WHERE id = ?",
            (ref.url, ref.own, ref.agent, ref.status, listing_id),
        )
        # The seller's page can already say what its result list says now. Then there is no reason to read it.
        earlier = ListingFields.model_validate_json(known["fields"])
        fields = ref.fields.completed_by(earlier)
        is_changed = fields != earlier
        if ListingFields.model_validate_json(known["list_fields"]) != ref.fields:
            db.execute(
                "UPDATE listings SET fields = ?, list_fields = ? WHERE id = ?",
                (fields.model_dump_json(), ref.fields.model_dump_json(), listing_id),
            )
        if is_changed or (ref.status is Status.FOR_SALE and known["status"] != Status.FOR_SALE):
            # The seller's page can be another listing of this home. It must be read again too.
            db.execute(f"UPDATE listings SET has_details = 0 WHERE home_id IN {MEMBERS}", (home_id,))

    def with_known_seller(self, ref: ListingRef, readers: Collection[str]) -> ListingRef | None:
        """The entry with the seller's listing that an earlier round found, at one of these readers.

        A sold one does not count, because the home can have a new listing.
        """
        with self._database.connect() as db:
            entry = _find(db, _id_of(ref))
            if entry is None:
                return None
            row = db.execute(
                f"""SELECT source, external_id, url FROM listings
                WHERE own AND status = ? AND home_id IN {MEMBERS}
                    AND source IN ({", ".join("?" * len(readers))})""",
                (Status.FOR_SALE, entry["home_id"], *readers),
            ).fetchone()
        if row is None:
            return None
        seller = ListingId(source=row["source"], external_id=row["external_id"])
        return ref.model_copy(update={"seller_listing": seller, "seller_url": row["url"]})

    def to_read(self, refs: Iterable[ListingRef], reader_version: int) -> list[ListingRef]:
        """The homes for sale whose seller's page we must read.

        We have not read it since the home's entry in the result list changed, or an older reader read it. A
        newer reader can read more, so each page is read once more.
        """
        with self._database.connect() as db:
            done = {
                ListingId(source=row["source"], external_id=row["external_id"])
                for row in db.execute(
                    "SELECT source, external_id FROM listings WHERE has_details AND reader_version >= ?",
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
            kept = {name: getattr(earlier, name) for name in details.unreadable - {"text", "photos", "shop"}}
            in_list = ListingFields.model_validate_json(known["list_fields"])
            fields = details.fields.completed_by(in_list).completed_by(ListingFields(**kept))
            text = known["text"] if "text" in details.unreadable else details.text
            status = known["status"]
            if details.is_sold:
                status = Status.SOLD
            elif details.is_sold is False and status == Status.SOLD:
                # "gone" stays, because only a result list decides that.
                status = Status.FOR_SALE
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
            if "photos" not in details.unreadable:
                save_photos(db, known["id"], details.photos)
            # A page that the site gives ends the count of misses on the listing of the index.
            db.execute(
                "UPDATE listings SET misses = 0, first_miss = NULL, missed_by = NULL"
                " WHERE source = ? AND external_id = ?",
                (ref.source, ref.external_id),
            )
            _record(db, known["home_id"], at)

    def save_miss(self, ref: ListingRef, seller: str, at: datetime) -> None:
        """Count that the site of `seller` had no page for the home of this entry of an index.

        The count and the time of the first stand on the listing of the index, not on the seller's, which
        only a found page creates. A new seller starts the count again, because the old one said nothing
        about the new page. Nothing of this is a change of the home, so its history shows nothing.
        """
        with self._database.connect() as db:
            db.execute(
                """UPDATE listings
                   SET misses = iif(missed_by = ?, misses, 0) + 1,
                       first_miss = iif(missed_by = ?, first_miss, ?),
                       missed_by = ?
                   WHERE source = ? AND external_id = ?""",
                (seller, seller, at.isoformat(), seller, ref.source, ref.external_id),
            )

    def changed_parts(self, refs: Iterable[ListingRef]) -> list[tuple[ListingRef, Problem]]:
        """The parts that we could not read on the sellers' pages of these homes, with the homes."""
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
        return [
            (ref, problem)
            for ref in refs
            if ref.seller_listing
            for problem in problems.get(ref.seller_listing, ())
        ]

    def mark_gone(
        self,
        source: str,
        area: Area,
        home_types: Collection[HomeType],
        seen: set[str],
        at: datetime,
        switched_on: Collection[str],
    ) -> int:
        """Mark the listings of these types in this area that the source no longer shows.

        An index that is switched off cannot say that a home is still for sale. Its last word ends when an
        index that is on has shown the home too, and none of them shows it now. Returns how many homes no
        index shows any more.
        """
        with self._database.connect() as db:
            rows = db.execute(
                f"""SELECT listings.id, external_id, status, coalesce(same_as, homes.id) AS first_id
                FROM listings JOIN listing_areas ON listing_id = listings.id JOIN homes ON homes.id = home_id
                WHERE source = ? AND area = ?
                    -- The type that this source gives. Another source can give the same home another one.
                    AND coalesce(json_extract(place, '$[3]'), home_type)
                        IN ({", ".join("?" * len(home_types))})""",
                (source, str(area), *home_types),
            ).fetchall()
            missing = [row for row in rows if row["external_id"] not in seen]
            ended = [(row["id"], row["first_id"]) for row in missing if row["status"] == Status.FOR_SALE]
            _end(db, [listing_id for listing_id, _ in ended])
            for home_id in {row["first_id"] for row in missing}:
                shown = db.execute(
                    f"""SELECT id, source FROM listings WHERE home_id IN {MEMBERS} AND status = ?
                    AND id IN (SELECT listing_id FROM listing_areas)""",
                    (home_id, Status.FOR_SALE),
                ).fetchall()
                if shown and all(row["source"] not in switched_on for row in shown):
                    _end(db, [row["id"] for row in shown])
                    ended += [(row["id"], home_id) for row in shown]
            changed = {home_id for _, home_id in ended}
            for home_id in changed:
                _record(db, home_id, at)
            homes = [read_home(db, home_id) for home_id in changed]
        return sum(home is not None and home.status is Status.GONE for home in homes)


def first_id(db: sqlite3.Connection, home_id: int) -> int:
    """The stored home that stands for this one: itself, or the one that it is combined with."""
    row = db.execute("SELECT coalesce(same_as, id) FROM homes WHERE id = ?", (home_id,)).fetchone()
    return int(row[0]) if row else home_id


def _end(db: sqlite3.Connection, listing_ids: Iterable[int]) -> None:
    """These listings are no longer in the result lists."""
    db.executemany("UPDATE listings SET status = ? WHERE id = ?", [(Status.GONE, one) for one in listing_ids])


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
    home_id = first_id(db, home_id)
    listings = db.execute(
        f"SELECT id, status, fields, has_details AS is_read FROM listings WHERE home_id IN {MEMBERS}",
        (home_id,),
    ).fetchall()
    changed = [listing["id"] for listing in listings if _take_snapshot(db, listing, at)]
    if not changed:
        return
    home = read_home(db, home_id)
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
        f"""SELECT listing_id, taken, snapshots.status, snapshots.fields, is_read FROM snapshots
        JOIN listings ON listings.id = listing_id WHERE home_id IN {MEMBERS}
        ORDER BY listing_id, snapshots.id""",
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


def read_home(db: sqlite3.Connection, home_id: int) -> Home | None:
    """The home with this id, or the one that it is combined with, inside a transaction."""
    rows = db.execute(f"{_SELECT} WHERE homes.id IN {MEMBERS} {_ORDER}", (home_id,)).fetchall()
    return _home(rows) if rows else None


def _home(rows: Sequence[sqlite3.Row]) -> Home:
    """One home for all rows with the same home."""
    first = rows[0]
    documents = tuple(
        sorted(
            {one.id: one for row in rows for one in _DOCUMENTS.validate_json(row["documents"])}.values(),
            key=lambda one: one.url is not None,
        )
    )
    home = Home(
        id=first["home_id"],
        address=Address(street=first["street"], postcode=first["postcode"], city=first["city"]),
        home_type=HomeType(first["home_type"]),
        areas=frozenset(area for row in rows for area in _areas(row)),
        listings=tuple(_listing(row) for row in rows),
        address_lookup=_address_lookup(first),
        surroundings=Surroundings.model_validate_json(first["surroundings"]),
        # When two homes turn out to be one, the correction of the first counts.
        corrections={
            key: one
            for row in reversed(rows)
            for key, one in _CORRECTIONS.validate_json(row["corrections"]).items()
        },
        # A home has one row for each listing, and each row has all its documents.
        documents=documents,
        possible_duplicates=_ids(first["duplicates"]),
        kept_apart=_ids(first["apart"]),
        electrical=electrical_state_of(documents),
    )
    stored = _home_reading(first["home_reading"])
    if stored is None:
        return home
    reading, versions = stored
    texts = {id_: text for _, id_, text in texts_of(home)}
    is_old = versions != (PROMPT_VERSION, SCHEMA_VERSION) or texts != reading.texts
    if is_old:
        reading = still_said(reading, texts)
    return home.model_copy(update={"reading": reading.model_copy(update={"is_old": is_old})})


def _home_reading(text: str | None) -> tuple[HomeReading, tuple[str, str]] | None:
    """The last reading of the home, with the versions of its prompt and its schema."""
    if text is None:
        return None
    row, parts = json.loads(text), json.loads(text)["found"]
    return (
        HomeReading(
            at=datetime.fromisoformat(row["at"]),
            model=row["model"],
            fingerprint=row["fingerprint"],
            found=HomeFacts.model_validate(parts["found"]),
            texts=parts.get("texts", {}),
            sources=parts.get("sources", {}),
            photos=tuple(parts.get("photos", ())),
            missed=tuple(parts.get("missed", ())),
            photo_source=parts.get("photo_source", ""),
            findings=tuple(CitedFinding.model_validate(one) for one in parts.get("findings", ())),
        ),
        (row["prompt_version"], row["schema_version"]),
    )


def _is_stale(versions: tuple[str, str], reading: HomeReading, home: Home) -> bool:
    """Whether the texts of the home have changed since this reading, or its versions are old.

    Photos and findings can change too; the reading desk compares the whole fingerprint before it reads.
    """
    if versions != (PROMPT_VERSION, SCHEMA_VERSION):
        return True
    return {id_: text for _, id_, text in texts_of(home)} != reading.texts


def _ids(text: str | None) -> tuple[int, ...]:
    return tuple(sorted(int(one) for one in (text or "").split(",") if one))


def _address_lookup(row: sqlite3.Row) -> AddressLookup | None:
    if row["looked_up"] is None:
        return None
    found = None
    if row["register_id"] is not None:
        names = ("register_id", "municipality", "latitude", "longitude", "is_house_number")
        found = RegisteredAddress(**{name: row[name] for name in names})
    return AddressLookup(looked_up=datetime.fromisoformat(row["looked_up"]), found=found)


def _areas(row: sqlite3.Row) -> list[Area]:
    return [Area.parse(area) for area in (row["areas"] or "").split(",") if area]


def _listing(row: sqlite3.Row) -> Listing:
    problems = _PROBLEMS.validate_json(row["problems"])
    return Listing(
        id=row["id"],
        home_id=row["home_id"],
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
        case_number=row["case_number"],
        shop=_shop(row),
        misses=row["misses"],
        first_miss=datetime.fromisoformat(row["first_miss"]) if row["first_miss"] else None,
        missed_by=row["missed_by"],
    )


def _shop(row: sqlite3.Row) -> Shop | None:
    """The shop that the listing names, when we know one."""
    if row["shop"] is None:
        return None
    values = json.loads(row["shop"])
    return Shop(
        agent=values["agent"],
        number=values["number"],
        link=values["link"],
        name=values["name"],
        email=values["email"],
        read=datetime.fromisoformat(values["read"]) if values["read"] else None,
    )
