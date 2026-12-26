"""The SQLite database: opening, migrations and queries."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from importlib import resources
from pathlib import Path

from boligradar.model import Address, Home, HomeType, Listing, ListingFields


class DatabaseTooNew(Exception):
    """The file comes from a newer version of Boligradar."""


def migrations() -> list[tuple[int, str]]:
    """All migrations as (version, SQL), in order."""
    files = [
        f
        for f in resources.files("boligradar.app").joinpath("migrations").iterdir()
        if f.name.endswith(".sql")
    ]
    found = sorted((int(f.name.split("_")[0]), f.read_text(encoding="utf-8")) for f in files)
    versions = [version for version, _ in found]
    if versions != list(range(1, len(found) + 1)):
        raise RuntimeError(f"migrations must be numbered 1, 2, 3 without gaps, found {versions}")
    return found


class Database:
    """Opens a connection per unit of work, so threads never share one."""

    def __init__(self, file: Path) -> None:
        self._file = file
        file.parent.mkdir(parents=True, exist_ok=True)
        self._migrate()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """One transaction: committed at the end, rolled back on an error."""
        connection = sqlite3.connect(self._file, timeout=30)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            with connection:
                yield connection
        finally:
            connection.close()

    def _migrate(self) -> None:
        with self._connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            current: int = db.execute("PRAGMA user_version").fetchone()[0]
        steps = migrations()
        if current > len(steps):
            raise DatabaseTooNew(f"{self._file} has version {current}, but this program knows {len(steps)}")
        for version, sql in steps[current:]:
            with self._connect() as db:
                db.executescript(f"BEGIN; {sql}; PRAGMA user_version = {version}; COMMIT;")

    @property
    def version(self) -> int:
        with self._connect() as db:
            return int(db.execute("PRAGMA user_version").fetchone()[0])

    def save_listings(self, listings: Iterable[Listing]) -> None:
        """Add new listings with their homes, and update known ones."""
        with self._connect() as db:
            for listing in listings:
                known = db.execute(
                    "SELECT home_id FROM listings WHERE source = ? AND external_id = ?",
                    (listing.source, listing.external_id),
                ).fetchone()
                address = (
                    listing.address.street,
                    listing.address.postcode,
                    listing.address.city,
                    listing.home_type,
                )
                if known:
                    home_id = known["home_id"]
                    db.execute(
                        "UPDATE homes SET street = ?, postcode = ?, city = ?, home_type = ? WHERE id = ?",
                        (*address, home_id),
                    )
                else:
                    home_id = db.execute(
                        "INSERT INTO homes (street, postcode, city, home_type) VALUES (?, ?, ?, ?)", address
                    ).lastrowid
                db.execute(
                    """INSERT INTO listings (home_id, source, external_id, url, fields) VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT (source, external_id)
                    DO UPDATE SET url = excluded.url, fields = excluded.fields""",
                    (
                        home_id,
                        listing.source,
                        listing.external_id,
                        listing.url,
                        listing.fields.model_dump_json(),
                    ),
                )

    def homes(self) -> list[Home]:
        with self._connect() as db:
            rows = db.execute(
                """SELECT homes.*, listings.fields FROM homes JOIN listings ON listings.home_id = homes.id
                ORDER BY homes.id"""
            ).fetchall()
        return [_home(row) for row in rows]

    def home(self, home_id: int) -> Home | None:
        with self._connect() as db:
            row = db.execute(
                """SELECT homes.*, listings.fields FROM homes JOIN listings ON listings.home_id = homes.id
                WHERE homes.id = ?""",
                (home_id,),
            ).fetchone()
        return _home(row) if row else None


def _home(row: sqlite3.Row) -> Home:
    return Home(
        id=row["id"],
        address=Address(street=row["street"], postcode=row["postcode"], city=row["city"]),
        home_type=HomeType(row["home_type"]),
        fields=ListingFields.model_validate_json(row["fields"]),
    )
