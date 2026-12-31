"""Stores what the user says about the facts that a model read."""

from __future__ import annotations

import json
from datetime import datetime

from boligradar.app.storage.database import Database
from boligradar.app.storage.home_store import MEMBERS, first_id
from boligradar.model import FactValue


class CorrectionStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def correct(self, home_id: int, fact: str, value: FactValue | None, at: datetime) -> None:
        """None rejects what the model read, and leaves the fact unknown."""
        with self._database.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO fact_corrections VALUES (?, ?, ?, ?)",
                (first_id(db, home_id), fact, json.dumps(value), at.isoformat()),
            )

    def take_back(self, home_id: int, fact: str) -> None:
        """Also from the homes that are combined with this one."""
        with self._database.connect() as db:
            db.execute(
                f"DELETE FROM fact_corrections WHERE fact = ? AND home_id IN {MEMBERS}", (fact, home_id)
            )
