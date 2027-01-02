"""Stores the questions that the household asks of every home."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

from boligradar.app.storage.database import Database
from boligradar.facts import FACTS, FactType, own_fact
from boligradar.model import in_english
from boligradar.search.fields import FIELDS, Field, fields_with
from boligradar.search.search import Search, uses_field, without_field


class OwnQuestionStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def all(self) -> dict[str, FactType]:
        """The oldest question comes first."""
        with self._database.connect() as db:
            rows = db.execute("SELECT name, text FROM own_questions ORDER BY at, key").fetchall()
        return {one.key: one for one in (own_fact(row["name"], row["text"]) for row in rows)}

    def facts(self) -> Mapping[str, FactType]:
        """All facts that a model looks for now."""
        return {**FACTS, **self.all()}

    def fields(self) -> Mapping[str, Field]:
        """All fields that a search can use now."""
        own = self.all()
        return fields_with(own.values()) if own else FIELDS

    def add(self, question: FactType, at: datetime) -> None:
        with self._database.connect() as db:
            db.execute(
                "INSERT INTO own_questions VALUES (?, ?, ?, ?)",
                (question.key, in_english(question.label), question.ask, at.isoformat()),
            )

    def remove(self, key: str) -> None:
        """Also from the searches, and from what they were at the last visit. The answers stay."""
        with self._database.connect() as db:
            for table, name, column in (("searches", "id", "body"), ("visits", "search_id", "search")):
                for row in db.execute(f"SELECT {name} AS id, {column} AS body FROM {table}").fetchall():
                    search = Search.model_validate_json(row["body"])
                    if uses_field(search, key):
                        body = without_field(search, key).model_dump_json()
                        db.execute(f"UPDATE {table} SET {column} = ? WHERE {name} = ?", (body, row["id"]))
            db.execute("DELETE FROM own_questions WHERE key = ?", (key,))
