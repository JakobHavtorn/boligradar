"""Stores the conversations with the model about homes."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from boligradar.app.database import Database
from boligradar.app.home_store import MEMBERS, first_id
from boligradar.extraction.answering import Part
from boligradar.extraction.harness import Json
from boligradar.model import Frozen


class State(StrEnum):
    ANSWERING = "answering"
    DONE = "done"
    STOPPED = "stopped"
    FAILED = "failed"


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
    state: State = State.ANSWERING
    problem: str | None = None
    looked_up: tuple[LookUp, ...] = ()
    parts: tuple[Part, ...] = ()
    question_for_agent: str | None = None
    model: str | None = None


class ExchangeStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def of_home(self, search_id: int, home_id: int) -> list[Exchange]:
        """The oldest comes first. Those of all homes that are combined with this one are in it."""
        with self._database.connect() as db:
            rows = db.execute(
                f"SELECT body FROM exchanges WHERE search_id = ? AND home_id IN {MEMBERS} ORDER BY id",
                (search_id, home_id),
            ).fetchall()
        return [Exchange.model_validate_json(row["body"]) for row in rows]

    def add(self, search_id: int, home_id: int, exchange: Exchange) -> None:
        """Nothing happens when the search is gone by now."""
        with self._database.connect() as db:
            db.execute(
                """INSERT INTO exchanges (search_id, home_id, body)
                SELECT id, ?, ? FROM searches WHERE id = ?""",
                (first_id(db, home_id), exchange.model_dump_json(), search_id),
            )

    def delete(self, search_id: int, home_id: int) -> None:
        with self._database.connect() as db:
            db.execute(
                f"DELETE FROM exchanges WHERE search_id = ? AND home_id IN {MEMBERS}", (search_id, home_id)
            )
