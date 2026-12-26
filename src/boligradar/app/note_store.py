"""Stores what the user writes about a home. All searches share it."""

from __future__ import annotations

from boligradar.app.database import Database
from boligradar.model import Frozen


class Question(Frozen):
    """Something to ask the agent."""

    text: str
    is_answered: bool = False


class Notes(Frozen):
    text: str = ""
    questions: tuple[Question, ...] = ()


class NoteStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def get(self, home_id: int) -> Notes:
        with self._database.connect() as db:
            row = db.execute("SELECT body FROM notes WHERE home_id = ?", (home_id,)).fetchone()
        return Notes.model_validate_json(row["body"]) if row else Notes()

    def save(self, home_id: int, notes: Notes) -> None:
        with self._database.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO notes (home_id, body) VALUES (?, ?)",
                (home_id, notes.model_dump_json()),
            )
