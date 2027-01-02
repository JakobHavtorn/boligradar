"""Prepares viewings, and remembers the last preparation of each home."""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import datetime

from boligradar.app.assistant.viewing_points import brief_for
from boligradar.app.home_page.home_desk import HomeDesk
from boligradar.app.home_page.house_view import HouseView
from boligradar.app.reading.model_desk import ModelDesk, Purpose
from boligradar.app.storage.database import Database
from boligradar.app.storage.home_store import MEMBERS, first_id, now
from boligradar.app.storage.reading_store import Versions
from boligradar.extraction.briefing import (
    PROMPT_VERSION,
    SCHEMA_VERSION,
    Brief,
    Briefing,
    question_about,
    read_notes,
)
from boligradar.model import Frozen, Home, Language, TextKey, in_english, sentence
from boligradar.search.search import Search

_VERSIONS = Versions(PROMPT_VERSION, SCHEMA_VERSION)
_TIMEOUT = 180


def _price(price: object, language: Language | None) -> str:
    """Numbers keep the Danish format in both languages, and so does the word for a missing price."""
    if isinstance(price, (int, float)):
        return f"{price:,}".replace(",", ".") + " kr."
    return "ukendt" if language is Language.DANISH else "unknown"


class Preparation(Frozen):
    """What the household takes to a viewing."""

    at: datetime
    model: str
    is_private_open: bool  # whether the search of the household is in it
    fingerprint: str  # of the data that it rests on
    title: str  # the address
    price: str
    search: str | None  # its name
    unknown: tuple[str, ...]  # what the search asks for, and nobody states
    briefing: Briefing


class AlreadyPreparing(Exception):
    def __init__(self) -> None:
        why = sentence(TextKey.ERROR_ALREADY_PREPARING)
        super().__init__(in_english(why))
        self.why = why


class ViewingDesk:
    def __init__(
        self,
        database: Database,
        desk: HomeDesk,
        model: ModelDesk,
        clock: Callable[[], datetime] = now,
        language: Callable[[], Language | None] = lambda: None,
    ) -> None:
        # The chosen language, read for each viewing: the model writes in it, and so does the printed page.
        self.language = language
        self._database = database
        self._desk = desk
        self._model = model
        self._clock = clock
        self._lock = threading.Lock()
        self._busy: set[tuple[int, int]] = set()

    def prepare(self, home: Home, search_id: int, *, is_private_open: bool) -> Preparation:
        """Waits for the model. Raises AlreadyPreparing, ModelOff and HarnessError."""
        key = (search_id, home.id)
        with self._lock:
            if key in self._busy:
                raise AlreadyPreparing
            self._busy.add(key)
        try:
            language = self.language()
            view, search, brief = self._look(home, search_id, is_private_open=is_private_open)
            reply = self._model.ask(Purpose.ASSISTANT, question_about(brief, language), _VERSIONS, _TIMEOUT)
            price = view.values["price"]
            made = Preparation(
                at=self._clock(),
                model=reply.model,
                is_private_open=is_private_open,
                fingerprint=brief.fingerprint,
                title=f"{view.street}, {view.postcode} {view.city}",
                price=_price(price, language),
                search=search.name if is_private_open else None,
                unknown=tuple(one.text for one in brief.points.values() if one.kind == "unknown"),
                briefing=read_notes(reply.answer, brief),
            )
            self._store(search_id, home.id, made)
            return made
        finally:
            with self._lock:
                self._busy.discard(key)

    def last(self, search_id: int, home_id: int) -> Preparation | None:
        with self._database.connect() as db:
            rows = db.execute(
                f"SELECT body FROM viewings WHERE search_id = ? AND home_id IN {MEMBERS}",
                (search_id, home_id),
            ).fetchall()
        found = [Preparation.model_validate_json(row["body"]) for row in rows]
        return max(found, key=lambda one: one.at, default=None)

    def is_old(self, home: Home, search_id: int, made: Preparation) -> bool:
        """Whether the data has changed since."""
        _, _, brief = self._look(home, search_id, is_private_open=made.is_private_open)
        return brief.fingerprint != made.fingerprint

    def _look(self, home: Home, search_id: int, *, is_private_open: bool) -> tuple[HouseView, Search, Brief]:
        search = self._desk.searches.get(search_id)
        if search is None:
            raise LookupError(f"there is no search {search_id}")
        if not is_private_open:
            search = Search(name="Home")
        view = self._desk.view(home, search, search_id if is_private_open else None)
        return view, search, brief_for(view, home, search, self._desk.questions.fields())

    def _store(self, search_id: int, home_id: int, made: Preparation) -> None:
        """Nothing happens when the search is gone by now."""
        with self._database.connect() as db:
            db.execute(
                """INSERT OR REPLACE INTO viewings (search_id, home_id, body)
                SELECT id, ?, ? FROM searches WHERE id = ?""",
                (first_id(db, home_id), made.model_dump_json(), search_id),
            )
