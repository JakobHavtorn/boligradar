"""Stores the language that the user chose."""

from __future__ import annotations

from boligradar.app.storage.database import Database
from boligradar.model import Language


class LanguageStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def get(self) -> Language | None:
        """None until the user or the page chose one."""
        with self._database.connect() as db:
            row = db.execute("SELECT code FROM language").fetchone()
        return Language(row["code"]) if row else None

    def set(self, language: Language) -> None:
        with self._database.connect() as db:
            db.execute("INSERT OR REPLACE INTO language (id, code) VALUES (1, ?)", (language,))
