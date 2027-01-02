"""Counts the homes that a model has read, and what the user allows for a day.

The readings themselves are in `home_reading_store`. The old tables `readings` and `photo_readings` still
hold what earlier, separate tasks found.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import NamedTuple

from boligradar.app.storage.database import Database


class Versions(NamedTuple):
    """What a call can be compared by later."""

    prompt: str
    schema: str


class ReadingStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def homes_since(self, moment: datetime) -> int:
        """How many homes a model has read since then."""
        with self._database.connect() as db:
            row = db.execute(
                """SELECT count(DISTINCT home_id) FROM listings JOIN (
                    SELECT listing_id, at FROM readings UNION ALL SELECT listing_id, at FROM photo_readings
                    UNION ALL SELECT home_id, at FROM home_readings
                ) ON listing_id = listings.id
                WHERE julianday(at) >= julianday(?)""",
                (moment.isoformat(),),
            ).fetchone()
        return int(row[0])

    def more_on(self, day: date) -> int:
        """How many homes the user allowed for this day, above the limit of the settings."""
        with self._database.connect() as db:
            row = db.execute("SELECT homes FROM more_readings WHERE day = ?", (day.isoformat(),)).fetchone()
        return int(row[0]) if row else 0

    def allow_more(self, day: date, homes: int) -> None:
        with self._database.connect() as db:
            db.execute(
                """INSERT INTO more_readings VALUES (?, ?)
                ON CONFLICT (day) DO UPDATE SET homes = homes + excluded.homes""",
                (day.isoformat(), homes),
            )
