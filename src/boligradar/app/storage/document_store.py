"""Stores the documents that the user adds to a home, and what a model read in them."""

from __future__ import annotations

from datetime import datetime
from typing import NamedTuple

from boligradar.app.storage.database import Database
from boligradar.app.storage.home_store import first_id
from boligradar.extraction.documents import PROMPT_VERSION, SCHEMA_VERSION
from boligradar.model import DocumentKind, DocumentReading, ReportPart
from boligradar.reports import NO_PERIOD, Period


class ReportAbout(NamedTuple):
    """The period that page 1 of a report states, and the part of an apartment that it is about."""

    period: Period = NO_PERIOD
    part: ReportPart | None = None


class DocumentStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def add(
        self,
        home_id: int,
        kind: DocumentKind,
        name: str,
        pages: int,
        at: datetime,
        url: str | None = None,
        about: ReportAbout | None = None,
    ) -> int:
        """Its id. No document gets the same id later."""
        about = about or ReportAbout()
        start, end = (None if day is None else day.isoformat() for day in about.period)
        with self._database.connect() as db:
            made = db.execute(
                """INSERT INTO home_documents (home_id, kind, name, added, pages, url, period_start,
                    period_end, part)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (first_id(db, home_id), kind, name, at.isoformat(), pages, url, start, end, about.part),
            )
            assert made.lastrowid
            return made.lastrowid

    def home_of(self, document_id: int) -> int | None:
        with self._database.connect() as db:
            row = db.execute("SELECT home_id FROM home_documents WHERE id = ?", (document_id,)).fetchone()
        return int(row["home_id"]) if row else None

    def add_reading(self, document_id: int, reading: DocumentReading) -> None:
        """Nothing happens when the document is gone by now."""
        with self._database.connect() as db:
            db.execute(
                """INSERT INTO document_readings (document_id, prompt_version, schema_version, result)
                SELECT id, ?, ?, ? FROM home_documents WHERE id = ?""",
                (PROMPT_VERSION, SCHEMA_VERSION, reading.model_dump_json(), document_id),
            )

    def delete(self, document_id: int) -> None:
        """With all that a model read in it."""
        with self._database.connect() as db:
            db.execute("DELETE FROM document_readings WHERE document_id = ?", (document_id,))
            db.execute("DELETE FROM home_documents WHERE id = ?", (document_id,))
