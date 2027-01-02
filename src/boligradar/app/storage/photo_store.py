"""Stores the addresses of the photos of the listings, and what a model saw in them.

Nothing writes new looks: one reading of a home now holds the photos that it got. The old looks still prove
facts of readings before that, so their photos stay.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from typing import Any, NamedTuple

from boligradar.app.storage.database import Database
from boligradar.model import Home, Photo, PhotoFacts, Status


class Look(NamedTuple):
    """One time that a model looked at the photos of a listing."""

    at: datetime
    model: str
    prompt_version: str
    schema_version: str
    offered: tuple[str, ...]  # the addresses of all photos that the listing had
    shown: tuple[str, ...]  # the addresses of those that the model got
    found: PhotoFacts


def save_photos(db: sqlite3.Connection, listing_id: int, photos: Sequence[Photo]) -> None:
    """Store the photos that the page of a listing has now, inside a transaction."""
    db.execute("DELETE FROM listing_photos WHERE listing_id = ?", (listing_id,))
    db.executemany(
        "INSERT INTO listing_photos VALUES (?, ?, ?, ?, ?)",
        [(listing_id, at, one.url, one.caption, one.is_floor_plan) for at, one in enumerate(photos)],
    )


class PhotoStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def of_listings(self, listing_ids: Iterable[int]) -> dict[int, list[Photo]]:
        """The photos of each listing that has any, in the order of its page."""
        found = defaultdict(list)
        for row in self._rows("SELECT * FROM listing_photos WHERE {} ORDER BY position", listing_ids):
            found[row["listing_id"]].append(
                Photo(url=row["url"], caption=row["caption"], is_floor_plan=bool(row["is_floor_plan"]))
            )
        return dict(found)

    def of_home(self, home: Home) -> list[Photo]:
        """The photos of the best listing that has any."""
        photos = self.of_listings(one.id for one in home.ranked)
        return next((photos[one.id] for one in home.ranked if one.id in photos), [])

    def last_looks(self, listing_ids: Iterable[int]) -> dict[int, Look]:
        """The last time that a model looked at the photos of each listing, if one has."""
        return {
            row["listing_id"]: Look(
                datetime.fromisoformat(row["at"]),
                row["model"],
                row["prompt_version"],
                row["schema_version"],
                tuple(json.loads(row["offered"])),
                tuple(json.loads(row["shown"])),
                PhotoFacts.model_validate_json(row["result"]),
            )
            for row in self._rows("SELECT * FROM photo_readings WHERE {} ORDER BY id", listing_ids)
        }

    def wanted_since(self, moment: datetime) -> set[str]:
        """The addresses of the photos of homes that are for sale, or that something changed about since then.

        A photo counts too when it proves a fact or has a label, also when the page no longer has it.
        """
        with self._database.connect() as db:
            listing_ids = [
                row["id"]
                for row in db.execute(
                    """SELECT listings.id FROM listings JOIN homes ON homes.id = listings.home_id
                    WHERE coalesce(same_as, homes.id) IN (
                        SELECT coalesce(same_as, homes.id) FROM listings JOIN homes ON homes.id = home_id
                        -- Only a result list says that a home is for sale. The seller's page can stay behind.
                        WHERE (status = ? AND listings.id IN (SELECT listing_id FROM listing_areas))
                            OR julianday(updated) >= julianday(?))""",
                    (Status.FOR_SALE, moment.isoformat()),
                )
            ]
        offered = {one.url for photos in self.of_listings(listing_ids).values() for one in photos}
        proofs = {
            one.photo for look in self.last_looks(listing_ids).values() for one in look.found.facts.values()
        }
        with self._database.connect() as db:
            home_ids = [
                row[0]
                for row in db.execute(
                    """SELECT DISTINCT coalesce(same_as, homes.id) FROM homes JOIN listings
                    ON listings.home_id = homes.id
                    WHERE (status = ? AND listings.id IN (SELECT listing_id FROM listing_areas))
                        OR julianday(listings.updated) >= julianday(?)""",
                    (Status.FOR_SALE, moment.isoformat()),
                )
            ]
            readings = (
                db.execute(
                    f"SELECT result FROM home_readings WHERE home_id IN ({', '.join('?' * len(home_ids))})",
                    home_ids,
                ).fetchall()
                if home_ids
                else []
            )
        proofs |= {url for row in readings for url in _photos_that_prove(json.loads(row["result"]))}
        with self._database.connect() as db:  # A label is of no use without its photos.
            labels = db.execute("SELECT material FROM labels WHERE medium = 'home'").fetchall()
        labelled = {one["url"] for row in labels for one in json.loads(json.loads(row["material"])["photos"])}
        return offered | proofs | labelled

    def _rows(self, query: str, listing_ids: Iterable[int]) -> list[sqlite3.Row]:
        """The rows of these listings. `query` has a place for the condition."""
        wanted = json.dumps(list(listing_ids))
        with self._database.connect() as db:
            return db.execute(
                query.format("listing_id IN (SELECT value FROM json_each(?))"), (wanted,)
            ).fetchall()


def _photos_that_prove(reading: Mapping[str, Any]) -> set[str]:
    """The addresses of the photos that the evidence of a reading cites."""
    photos = [one for one in reading.get("photos", ()) if isinstance(one, str)]
    numbers: set[int] = set()

    def facts_of(part: object) -> None:
        if isinstance(part, Mapping):
            for piece in part.get("evidence", ()):
                if isinstance(piece, Mapping) and isinstance(piece.get("photo"), int):
                    numbers.add(piece["photo"])

    found = reading.get("found", {})
    if isinstance(found, Mapping):
        for one in found.get("facts", {}).values():
            facts_of(one)
        for garage in found.get("parking", ()):
            if isinstance(garage, Mapping):
                for part in garage.values():
                    facts_of(part)
        for conflict in found.get("conflicts", ()):
            if isinstance(conflict, Mapping):
                for side in conflict.get("sides", ()):
                    facts_of(side)
    return {photos[number - 1] for number in numbers if 1 <= number <= len(photos)}
