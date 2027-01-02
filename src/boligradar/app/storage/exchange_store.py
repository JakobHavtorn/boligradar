"""Stores the conversations with the model."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import NamedTuple

from pydantic import model_validator

from boligradar.app.storage.database import Database
from boligradar.app.storage.home_store import MEMBERS, first_id
from boligradar.extraction.answering import Part, QuestionForAgent
from boligradar.extraction.harness import Json
from boligradar.model import Frozen, Sentence, unkeyed


class AnswerState(StrEnum):
    ANSWERING = "answering"
    DONE = "done"
    STOPPED = "stopped"
    FAILED = "failed"


class About(NamedTuple):
    """What a question is about: a home as a search sees it, all homes of the search, or all searches."""

    search_id: int | None  # None for the homes of all searches
    home_id: int | None = None


ALL_SEARCHES = About(None)


class LookUp(Frozen):
    """One use of a tool."""

    tool: str
    arguments: Json
    fingerprint: str = ""  # of what the tool says, from just before its use, to see later what has changed


class Exchange(Frozen):
    """A question and its answer, as far as it is there."""

    question: str
    at: datetime
    is_private_open: bool
    state: AnswerState = AnswerState.ANSWERING
    problem: Sentence | None = None
    looked_up: tuple[LookUp, ...] = ()
    parts: tuple[Part, ...] = ()
    remarks: tuple[str, ...] = ()  # of the tools, about how much is known
    question_for_agent: QuestionForAgent | None = None
    follow_ups: tuple[str, ...] = ()  # what the household can ask next
    model: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _read_old_problem(cls, data: object) -> object:
        """A problem stored before m8-18 is an English text, so it keeps showing as it is."""
        if isinstance(data, dict) and isinstance(data.get("problem"), str):
            data = {**data, "problem": unkeyed(data["problem"])}
        return data


class ExchangeStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def of(self, about: About) -> list[Exchange]:
        """The oldest comes first. Those of all homes that are combined with this one are in it."""
        with self._database.connect() as db:
            rows = db.execute(
                f"SELECT body FROM exchanges WHERE {_ABOUT} ORDER BY id", _given(about)
            ).fetchall()
        return [Exchange.model_validate_json(row["body"]) for row in rows]

    def add(self, about: About, exchange: Exchange) -> None:
        """Nothing happens when the search is gone by now."""
        with self._database.connect() as db:
            if about.search_id is None:
                db.execute("INSERT INTO exchanges (body) VALUES (?)", (exchange.model_dump_json(),))
                return
            home_id = None if about.home_id is None else first_id(db, about.home_id)
            db.execute(
                """INSERT INTO exchanges (search_id, home_id, body)
                SELECT id, ?, ? FROM searches WHERE id = ?""",
                (home_id, exchange.model_dump_json(), about.search_id),
            )

    def delete(self, about: About) -> None:
        with self._database.connect() as db:
            db.execute(f"DELETE FROM exchanges WHERE {_ABOUT}", _given(about))


# Without a home, it finds the questions about all homes of the search, and without a search those about all.
_ABOUT = f"search_id IS ? AND (home_id IN {MEMBERS} OR (home_id IS NULL AND ? IS NULL))"


def _given(about: About) -> tuple[int | None, int | None, int | None]:
    return about.search_id, about.home_id, about.home_id
