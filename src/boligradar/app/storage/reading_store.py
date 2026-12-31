"""Stores what a model read in the texts of the listings."""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterable
from datetime import date, datetime
from typing import NamedTuple

from boligradar.app.storage.database import Database
from boligradar.extraction.reading import PROMPT_VERSION, TextReading
from boligradar.facts import SCHEMA_VERSION
from boligradar.model import TextFacts


class Versions(NamedTuple):
    """What a call can be compared by later."""

    prompt: str
    schema: str


class Reading(NamedTuple):
    listing_id: int
    at: datetime
    text: str
    model: str
    prompt_version: str
    schema_version: str
    found: TextFacts

    @property
    def is_from_this_version(self) -> bool:
        return (self.prompt_version, self.schema_version) == (PROMPT_VERSION, SCHEMA_VERSION)


class ReadingStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def of_listings(self, listing_ids: Iterable[int]) -> dict[int, list[Reading]]:
        """The readings of each listing that has any. The newest comes last."""
        wanted = json.dumps(list(listing_ids))
        with self._database.connect() as db:
            rows = db.execute(
                """SELECT * FROM readings WHERE listing_id IN (SELECT value FROM json_each(?))
                ORDER BY id""",
                (wanted,),
            ).fetchall()
        found = defaultdict(list)
        for row in rows:
            found[row["listing_id"]].append(
                Reading(
                    row["listing_id"],
                    datetime.fromisoformat(row["at"]),
                    row["text"],
                    row["model"],
                    row["prompt_version"],
                    row["schema_version"],
                    TextFacts.model_validate_json(row["result"]),
                )
            )
        return dict(found)

    def homes_since(self, moment: datetime) -> int:
        """How many homes a model has read since then."""
        with self._database.connect() as db:
            row = db.execute(
                """SELECT count(DISTINCT home_id) FROM listings JOIN (
                    SELECT listing_id, at FROM readings UNION ALL SELECT listing_id, at FROM photo_readings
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

    def add(self, listing_id: int, text: str, model: str, reading: TextReading, at: datetime) -> None:
        found = TextFacts(
            facts=reading.facts,
            parking=reading.parking,
            unverified=tuple(sorted(reading.unverified)),
            questions=reading.questions,
            own_questions=reading.own_questions,
        )
        with self._database.connect() as db:
            reading_id = db.execute(
                """INSERT INTO readings
                    (listing_id, at, text, model, prompt_version, schema_version, result)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    listing_id,
                    at.isoformat(),
                    text,
                    model,
                    PROMPT_VERSION,
                    SCHEMA_VERSION,
                    found.model_dump_json(),
                ),
            ).lastrowid
            db.executemany(
                "INSERT INTO reading_attempts VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (reading_id, one.fact, one.number, json.dumps(one.value), one.quote, one.rejected)
                    for one in reading.attempts
                ],
            )
