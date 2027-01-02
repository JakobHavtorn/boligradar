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

    def at_once(self) -> int | None:
        """How many homes the model reads at the same time, as the page chose it.

        None when the page has not chosen, so the settings file counts.
        """
        with self._database.connect() as db:
            row = db.execute("SELECT homes FROM reading_at_once WHERE id = 1").fetchone()
        return int(row["homes"]) if row else None

    def set_at_once(self, homes: int) -> None:
        """Store the choice of the page: how many homes the model reads at the same time."""
        with self._database.connect() as db:
            db.execute(
                """INSERT INTO reading_at_once VALUES (1, ?)
                ON CONFLICT (id) DO UPDATE SET homes = excluded.homes""",
                (homes,),
            )

    def chosen_per_day(self) -> int | None:
        """How many homes the model may read by itself each day, as the user chose on the page.

        None until the page chose one."""
        with self._database.connect() as db:
            row = db.execute("SELECT homes FROM readings_per_day").fetchone()
        return int(row["homes"]) if row else None

    def choose_per_day(self, homes: int) -> None:
        """What the user chose on the page. It counts in place of the setting, until another choice."""
        with self._database.connect() as db:
            db.execute("INSERT OR REPLACE INTO readings_per_day (id, homes) VALUES (1, ?)", (homes,))
