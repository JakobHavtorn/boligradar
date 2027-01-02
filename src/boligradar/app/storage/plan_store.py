"""Stores which documents of local plans we asked for, and which homes got them."""

from __future__ import annotations

from datetime import datetime
from typing import NamedTuple

from boligradar.app.storage import sentences
from boligradar.app.storage.database import Database
from boligradar.model import Sentence


class PlanFile(NamedTuple):
    url: str
    at: datetime
    problem: Sentence | None  # why there is no file
    has_text: bool


class PlanStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def files(self) -> dict[str, PlanFile]:
        """By link."""
        with self._database.connect() as db:
            rows = db.execute("SELECT url, at, problem, has_text FROM plan_files").fetchall()
        return {
            row["url"]: PlanFile(
                row["url"],
                datetime.fromisoformat(row["at"]),
                sentences.one(row["problem"]) if row["problem"] else None,
                bool(row["has_text"]),
            )
            for row in rows
        }

    def save(
        self, url: str, at: datetime, problem: Sentence | None = None, *, has_text: bool = False
    ) -> None:
        """What became of the last request for a link."""
        text = None if problem is None else problem.model_dump_json()
        with self._database.connect() as db:
            db.execute(
                """INSERT INTO plan_files (url, at, problem, has_text) VALUES (?, ?, ?, ?)
                ON CONFLICT (url) DO UPDATE SET at = excluded.at, problem = excluded.problem,
                    has_text = excluded.has_text""",
                (url, at.isoformat(), text, has_text),
            )

    def forget_problems(self) -> None:
        """So that the links with a problem are tried again."""
        with self._database.connect() as db:
            db.execute("DELETE FROM plan_files WHERE problem IS NOT NULL")

    def deliveries(self) -> set[tuple[int, str]]:
        """The homes that got a plan, each with its link."""
        with self._database.connect() as db:
            rows = db.execute("SELECT home_id, url FROM plan_deliveries").fetchall()
        return {(row["home_id"], row["url"]) for row in rows}

    def deliver(self, home_id: int, url: str) -> None:
        with self._database.connect() as db:
            db.execute("INSERT INTO plan_deliveries VALUES (?, ?) ON CONFLICT DO NOTHING", (home_id, url))
