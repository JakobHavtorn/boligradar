"""Stores what the user writes about a home. All searches share it."""

from __future__ import annotations

from boligradar.app.storage.database import Database
from boligradar.app.storage.home_store import MEMBERS, first_id
from boligradar.model import Frozen


class Question(Frozen):
    """Something to ask the agent."""

    text: str
    is_answered: bool = False


class Notes(Frozen):
    text: str = ""
    questions: tuple[Question, ...] = ()  # for the agent


class NoteStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def get(self, home_id: int) -> Notes:
        """The notes of the home, followed by those of the homes that are combined with it."""
        with self._database.connect() as db:
            rows = db.execute(
                f"""SELECT body FROM notes WHERE home_id IN {MEMBERS} AND copied_to IS NOT ?
                ORDER BY home_id""",
                (home_id, first_id(db, home_id)),
            ).fetchall()
        found = [Notes.model_validate_json(row["body"]) for row in rows]
        return Notes(
            text="\n\n".join(notes.text for notes in found if notes.text),
            questions=tuple(question for notes in found for question in notes.questions),
        )

    def save(self, home_id: int, notes: Notes) -> None:
        """Store what the page shows, which includes the notes of all combined homes.

        Those keep their own notes with a mark, so that a home that was combined by mistake gets them back.
        """
        with self._database.connect() as db:
            first = first_id(db, home_id)
            db.execute(
                f"UPDATE notes SET copied_to = ? WHERE home_id IN {MEMBERS} AND home_id != ?",
                (first, first, first),
            )
            db.execute(
                "INSERT OR REPLACE INTO notes (home_id, body) VALUES (?, ?)",
                (first, notes.model_dump_json()),
            )
