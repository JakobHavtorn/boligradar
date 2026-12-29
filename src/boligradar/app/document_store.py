"""Stores the documents that the user adds to a home, and what a model read in them."""

from __future__ import annotations

from datetime import datetime

from boligradar.app.database import Database
from boligradar.app.home_store import first_id
from boligradar.extraction.documents import PROMPT_VERSION, SCHEMA_VERSION
from boligradar.model import DocumentKind, DocumentReading


class DocumentStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def add(
        self, home_id: int, kind: DocumentKind, name: str, pages: int, at: datetime, url: str | None = None
    ) -> int:
        """Its id. No document gets the same id later."""
        with self._database.connect() as db:
            made = db.execute(
                """INSERT INTO home_documents (home_id, kind, name, added, pages, url)
                VALUES (?, ?, ?, ?, ?, ?)""",
                (first_id(db, home_id), kind, name, at.isoformat(), pages, url),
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
