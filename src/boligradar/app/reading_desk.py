"""Reads homes with the model, one after the other, in the background."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Mapping, Sequence, Set
from datetime import datetime
from enum import StrEnum
from typing import NamedTuple, Protocol

from boligradar.app.home_store import HomeStore, now
from boligradar.app.model_desk import ModelDesk, ModelOff, Purpose, Versions
from boligradar.app.own_question_store import OwnQuestionStore
from boligradar.app.photo_desk import PhotoDesk
from boligradar.app.photo_files import PhotosUnavailable
from boligradar.app.reading_store import Reading, ReadingStore
from boligradar.extraction.harness import Event, HarnessError, Question, Reply, StillWorking
from boligradar.extraction.photos import PROMPT_VERSION as PHOTO_PROMPT_VERSION
from boligradar.extraction.quotes import normalise, tidy
from boligradar.extraction.reading import PROMPT_VERSION, read_text
from boligradar.facts import PHOTO_SCHEMA_VERSION, SCHEMA_VERSION, FactType, text_facts
from boligradar.model import Home, HomeType, Listing, ParkingKind

TEXT_VERSIONS = Versions(PROMPT_VERSION, SCHEMA_VERSION)
PHOTO_VERSIONS = Versions(PHOTO_PROMPT_VERSION, PHOTO_SCHEMA_VERSION)


class State(StrEnum):
    IDLE = "idle"
    WAITING = "waiting"
    READING = "reading"


class Progress(NamedTuple):
    state: State
    problem: str | None  # why the last reading of this home failed


class Supply(Protocol):
    """Gives homes to read when the user asked for none."""

    def next(self) -> int | None: ...

    def done(self, home_id: int, error: Exception | None) -> None: ...


class Stopped(Exception):
    """The user stopped the reading."""


class ReadingDesk:
    def __init__(
        self,
        homes: HomeStore,
        readings: ReadingStore,
        questions: OwnQuestionStore,
        model: ModelDesk,
        photos: PhotoDesk,
        clock: Callable[[], datetime] = now,
    ) -> None:
        self.supply: Supply | None = None
        self._homes = homes
        self._readings = readings
        self._questions = questions
        self._model = model
        self._photos = photos
        self._clock = clock
        self._lock = threading.Lock()
        self._waiting: list[int] = []
        self._is_woken = False  # whether something changed since the supply last had no home
        self._current: int | None = None
        self._stop = threading.Event()
        self._problems: dict[int, str] = {}
        self._thread: threading.Thread | None = None

    def read(self, home_id: int) -> None:
        """Read this home next: what is new, or all of it again when nothing is new.

        Raises ModelOff and HarnessError when no model can be asked.
        """
        if not self._model.is_on():
            raise ModelOff
        with self._lock:
            if home_id != self._current:
                self._waiting = [home_id, *(one for one in self._waiting if one != home_id)]
            self._problems.pop(home_id, None)
        self.wake()

    def wake(self) -> None:
        """Start to work, if there can be a home to read."""
        with self._lock:
            self._is_woken = True
            if self._thread is None:
                self._thread = threading.Thread(target=self._work, name="readings", daemon=True)
                self._thread.start()

    def stop(self, home_id: int) -> None:
        with self._lock:
            self._waiting = [one for one in self._waiting if one != home_id]
            if home_id == self._current:
                self._stop.set()

    def progress(self, home_id: int) -> Progress:
        with self._lock:
            if home_id == self._current:
                state = State.READING
            else:
                state = State.WAITING if home_id in self._waiting else State.IDLE
            return Progress(state, self._problems.get(home_id))

    @property
    def current(self) -> int | None:
        """The home that the model reads now."""
        return self._current

    @property
    def is_reading(self) -> bool:
        return self._current is not None

    def wait(self, seconds: float) -> None:
        """Wait until all is read. For tests."""
        if thread := self._thread:
            thread.join(seconds)

    def _work(self) -> None:
        while True:
            with self._lock:
                asked = self._waiting.pop(0) if self._waiting else None
                self._current = asked
                self._stop.clear()
                self._is_woken = False
            supplied = self._supplied() if asked is None else None
            home_id = supplied if asked is None else asked
            if home_id is None:
                with self._lock:
                    if self._waiting or self._is_woken:
                        continue
                    self._thread = None
                    return
            with self._lock:
                self._current = home_id
            error = self._read(home_id, is_asked=asked is not None)
            with self._lock:
                self._current = None
                if error and not isinstance(error, Stopped):
                    self._problems[home_id] = _in_words(error)
            if supplied is not None and self.supply:
                self.supply.done(home_id, error)

    def _supplied(self) -> int | None:
        try:
            return self.supply.next() if self.supply else None
        except Exception:
            # Without this, one fault would end all readings until the next start.
            logging.getLogger(__name__).exception("cannot choose a home to read")
            return None

    def _read(self, home_id: int, *, is_asked: bool) -> Exception | None:
        """Read the texts of one home that need it, and then its photos. Gives why it ended early.

        When the user asked and nothing needs it, the model reads all of the home again.
        """
        home = self._homes.get(home_id)
        if home is None:
            return None
        try:
            facts = text_facts(home.home_type, self._questions.facts())
            readings = self._readings.of_listings(one.id for one in home.listings)
            new = to_read(home, readings, facts)
            again = is_asked and not new and not self._photos.unseen([home], self._questions.facts())
            for listing, text in texts_of(home) if again else new:
                models: list[str] = []

                def ask(question: Question, models: list[str] = models) -> Reply:
                    reply = self._model.ask(Purpose.READING, question, TEXT_VERSIONS, report=self._look)
                    models.append(reply.model)
                    return reply

                found = read_text(text, known_fields(home), facts, ask)
                self._readings.add(listing.id, text, models[-1], found, self._clock())
            self._look_at_photos(home_id, again=again)
        except (Stopped, ModelOff, HarnessError, PhotosUnavailable) as error:
            return error
        except Exception as error:
            # The thread must go on, or the page would show a reading that never ends.
            logging.getLogger(__name__).exception("cannot read a home")
            return error
        return None

    def _look_at_photos(self, home_id: int, *, again: bool) -> None:
        """After the texts, because the photos need to show only what is still missing."""
        home = self._homes.get(home_id)
        if home is None:
            return
        for unseen in self._photos.unseen([home], self._questions.facts(), again=again).values():
            self._photos.look(
                unseen,
                known_fields(home),
                lambda question: self._model.ask(Purpose.PHOTOS, question, PHOTO_VERSIONS, report=self._look),
                lambda: self._look(StillWorking()),
            )

    def _look(self, _: Event) -> None:
        if self._stop.is_set():
            raise Stopped


def _in_words(error: Exception) -> str:
    if isinstance(error, (ModelOff, HarnessError, PhotosUnavailable)):
        return str(error)
    return f"The home could not be read because of a fault: {type(error).__name__}"


def texts_of(home: Home) -> list[tuple[Listing, str]]:
    """The listings with a text, in the order in which they count. A text that another one repeats is out."""
    seen: set[str] = set()
    found = []
    for listing in home.ranked:
        text = tidy(listing.text or "").strip()
        if text and normalise(text) not in seen:
            seen.add(normalise(text))
            found.append((listing, text))
    return found


def to_read(
    home: Home, readings: Mapping[int, Sequence[Reading]], facts: Mapping[str, FactType]
) -> list[tuple[Listing, str]]:
    """The texts that nobody has read as they are now, with the facts that we look for now."""
    own = {key for key, fact in facts.items() if fact.is_own}
    return [
        (listing, text)
        for listing, text in texts_of(home)
        if not _is_current(text, readings.get(listing.id, ()), own)
    ]


def _is_current(text: str, readings: Sequence[Reading], own: Set[str]) -> bool:
    if not readings or readings[-1].text != text or not readings[-1].is_from_this_version:
        return False
    return own <= set(readings[-1].found.own_questions)


_TYPES = {
    HomeType.HOUSE: "detached house (villa)",
    HomeType.TERRACED_HOUSE: "terraced house (rækkehus)",
    HomeType.APARTMENT: "apartment (ejerlejlighed)",
    HomeType.HOLIDAY_HOME: "holiday home (fritidsbolig)",
    HomeType.COOPERATIVE_HOME: "cooperative home (andelsbolig)",
    HomeType.PLOT: "plot without a building (byggegrund)",
}


def known_type(home: Home) -> str:
    return f"type: {_TYPES[home.home_type]}"


def known_fields(home: Home) -> str:
    """The fields that help to understand the text. The address and the price do not."""
    fields = home.fields
    lines = [known_type(home)]
    for label, value, unit in [
        ("living area", fields.living_area, " m²"),
        ("rooms", fields.rooms, ""),
        ("floors", fields.floors, ""),
        ("build year", fields.build_year, ""),
    ]:
        if value is not None:
            lines.append(f"{label}: {value}{unit}")
    for one in fields.covered_parking or ():
        name = "garage" if one.kind is ParkingKind.GARAGE else "carport"
        lines.append(f"{name}: {one.area} m²" if one.area else name)
    return "\n".join(lines)
