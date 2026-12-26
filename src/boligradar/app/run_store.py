"""Stores when each source was read for each area, and how that went."""

from __future__ import annotations

from datetime import datetime

from boligradar.app.database import Database
from boligradar.model import Area


class RunStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def start(self, source: str, area: Area, at: datetime) -> int:
        with self._database.connect() as db:
            run_id = db.execute(
                "INSERT INTO runs (source, area, started) VALUES (?, ?, ?)",
                (source, str(area), at.isoformat()),
            ).lastrowid
        assert run_id is not None
        return run_id

    def finish(self, run_id: int, at: datetime, found: int | None, error: str | None) -> None:
        """`found` is None when the run did not reach the end of the result list."""
        with self._database.connect() as db:
            db.execute(
                "UPDATE runs SET finished = ?, found = ?, error = ? WHERE id = ?",
                (at.isoformat(), found, error, run_id),
            )

    def last_found(self, source: str, area: Area) -> int | None:
        """How many homes the last complete result list had."""
        with self._database.connect() as db:
            row = db.execute(
                """SELECT found FROM runs WHERE source = ? AND area = ? AND found IS NOT NULL
                ORDER BY id DESC LIMIT 1""",
                (source, str(area)),
            ).fetchone()
        return int(row["found"]) if row else None
