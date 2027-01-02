"""Stores what one reading of all the texts and the photos of a home found, with the evidence of each fact.

The old tables `readings` and `photo_readings` keep what earlier, separate tasks found, until a later
migration removes them.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from datetime import datetime
from typing import NamedTuple

from boligradar.app.storage.database import Database
from boligradar.extraction.reading import PROMPT_VERSION, Attempt
from boligradar.facts import SCHEMA_VERSION
from boligradar.model import CitedFinding, HomeFacts, HomeReading

_PARTS = {"found", "texts", "sources", "photos", "missed", "photo_source", "findings"}


class StoredReading(NamedTuple):
    """One stored reading of a home, with the versions of its prompt and its schema."""

    reading: HomeReading  # with `is_old` False: the caller knows what changed since
    prompt_version: str
    schema_version: str

    @property
    def is_from_this_version(self) -> bool:
        return (self.prompt_version, self.schema_version) == (PROMPT_VERSION, SCHEMA_VERSION)


class HomeReadingStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def last(self, home_id: int) -> StoredReading | None:
        """The newest reading of this home, if one has."""
        with self._database.connect() as db:
            row = db.execute(
                "SELECT * FROM home_readings WHERE home_id = ? ORDER BY id DESC LIMIT 1", (home_id,)
            ).fetchone()
        return self._stored(row) if row else None

    def all_of(self, home_id: int) -> list[StoredReading]:
        """Every reading of this home, the oldest first. The page shows what changed in the texts."""
        with self._database.connect() as db:
            rows = db.execute(
                "SELECT * FROM home_readings WHERE home_id = ? ORDER BY id", (home_id,)
            ).fetchall()
        return [self._stored(row) for row in rows]

    def add(self, home_id: int, reading: HomeReading, attempts: Sequence[Attempt]) -> None:
        parts = reading.model_dump(include=_PARTS)
        with self._database.connect() as db:
            reading_id = db.execute(
                """INSERT INTO home_readings
                    (home_id, at, model, prompt_version, schema_version, fingerprint, result)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    home_id,
                    reading.at.isoformat(),
                    reading.model,
                    PROMPT_VERSION,
                    SCHEMA_VERSION,
                    reading.fingerprint,
                    json.dumps(parts),
                ),
            ).lastrowid
            db.executemany(
                "INSERT INTO home_reading_attempts VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (
                        reading_id,
                        one.fact,
                        one.number,
                        json.dumps(one.value),
                        json.dumps([evidence.model_dump() for evidence in one.evidence]),
                        json.dumps([reason.value for reason in one.reasons]),
                    )
                    for one in attempts
                ],
            )

    def _stored(self, row: sqlite3.Row) -> StoredReading:
        parts = json.loads(row["result"])
        return StoredReading(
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
            row["prompt_version"],
            row["schema_version"],
        )
