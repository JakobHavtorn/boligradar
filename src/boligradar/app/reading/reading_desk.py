"""Reads homes with the model in the background: several homes at the same time, in a pool."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Collection, Mapping, Sequence
from datetime import datetime
from enum import StrEnum
from typing import NamedTuple, Protocol

from boligradar.app.reading.model_desk import ModelDesk, ModelOff, Purpose
from boligradar.app.reading.photo_desk import PhotoDesk
from boligradar.app.storage.home_reading_store import HomeReadingStore
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.photo_files import PhotosUnavailable
from boligradar.app.storage.reading_store import Versions
from boligradar.app.work import Worker, in_words
from boligradar.extraction.harness import Event, HarnessError, Question, Reply, StillWorking
from boligradar.extraction.photos import choose
from boligradar.extraction.reading import PROMPT_VERSION, fingerprint_of, read_home, texts_of
from boligradar.facts import SCHEMA_VERSION, FactType, home_facts, photo_facts
from boligradar.model import (
    CitedFinding,
    DocumentKind,
    FactValue,
    Home,
    HomeFacts,
    HomeReading,
    HomeType,
    ParkingKind,
    Photo,
    Sentence,
    TextKey,
)

READER_VERSIONS = Versions(PROMPT_VERSION, SCHEMA_VERSION)
_MOST_FINDINGS = 40  # of all reports together, so that the question stays short


class ReadingState(StrEnum):
    IDLE = "idle"
    WAITING = "waiting"
    READING = "reading"


class Progress(NamedTuple):
    state: ReadingState
    problem: Sentence | None  # why the last reading of this home failed


class Supply(Protocol):
    """Gives homes to read when the user asked for none."""

    def next(self, busy: Collection[int]) -> int | None:
        """The home to read now. None while nothing is left. The homes that the desk reads now, or that
        the user asked for, come as `busy` and stay out, so that no home is read twice."""
        ...

    def done(self, home_id: int, error: Exception | None) -> None: ...


class Stopped(Exception):
    """The user stopped the reading."""


class Inputs(NamedTuple):
    """Everything that one reading of a home rests on."""

    texts: dict[str, str]  # by their id, such as "text:danbolig"
    sources: dict[str, str]  # the id of each text -> the source of its listing
    photos: tuple[str, ...]  # the addresses of the photos of the listing whose photos count
    photo_source: str  # the source of that listing
    findings: tuple[CitedFinding, ...]  # those that the model may cite, by their id
    facts: dict[str, FactType]  # the questions, by their keys

    @property
    def fingerprint(self) -> str:
        return fingerprint_of(self.texts, self.photos, [one.id for one in self.findings], self.facts)


def inputs_of(home: Home, facts: Mapping[str, FactType], photos: Sequence[Photo]) -> Inputs:
    """The inputs of one reading of this home: its texts, the addresses of its photos, the findings of its
    documents, and the questions."""
    listings = texts_of(home)
    return Inputs(
        texts={id_: text for _, id_, text in listings},
        sources={id_: listing.source for listing, id_, _ in listings},
        photos=tuple(one.url for one in photos),
        photo_source=next((listing.source for listing, _, _ in listings), ""),
        findings=findings_of(home),
        facts=dict(facts),
    )


def findings_of(home: Home) -> tuple[CitedFinding, ...]:
    """The findings of the home's documents that a reading may cite, by their id.

    A local plan is a rule about what may be built, and never says what this home is: it stays out. A
    document that nobody has read gives no findings.
    """
    found: list[CitedFinding] = []
    for document in home.current_documents:
        if document.kind is DocumentKind.PLAN or document.reading is None:
            continue
        for one in document.reading.findings:
            found.append(
                CitedFinding(
                    id=f"finding:{len(found) + 1}",
                    kind=document.kind,
                    page=one.page,
                    about=one.about,
                    quote=one.quote,
                    grade=one.grade,
                    at=document.period_start or document.added.date(),
                )
            )
    return tuple(found[:_MOST_FINDINGS])


def wants_reading(inputs: Inputs, stored: HomeReading | None) -> bool:
    """Whether a home needs a reading: it has something to read, and nobody has read it as it is now."""
    if not inputs.texts and not inputs.photos:
        return False  # No text and no photo: there is nothing that a model can read.
    return stored is None or stored.fingerprint != inputs.fingerprint


def corrections_of(home: Home) -> dict[str, FactValue]:
    """What the household says about the facts, so that the model knows the home as they do."""
    return {key: one.value for key, one in home.corrections.items() if one.value is not None}


class ReadingDesk:
    """Reads homes in a pool: up to `at_once` homes move through the pipeline at the same time.

    While the model reads one home, the photos of another download. A failure of one home ends its own
    reading and frees its place, and the others keep going.
    """

    def __init__(
        self,
        homes: HomeStore,
        home_readings: HomeReadingStore,
        questions: OwnQuestionStore,
        model: ModelDesk,
        photos: PhotoDesk,
        clock: Callable[[], datetime] = now,
        at_once: int = 1,  # homes at the same time. The page and the settings choose it.
    ) -> None:
        self.supply: Supply | None = None
        self._homes = homes
        self._home_readings = home_readings
        self._questions = questions
        self._model = model
        self._photos = photos
        self._clock = clock
        self._lock = threading.Lock()
        self._waiting: list[int] = []  # the homes that the user asked for, the newest first
        self._reading: dict[int, threading.Event] = {}  # each home that runs now, with its stop signal
        self._problems: dict[int, Sentence] = {}
        self._workers: list[Worker] = [
            Worker(f"readings-{number}", self._step) for number in range(1, at_once + 1)
        ]

    def read(self, home_id: int) -> None:
        """Read this home next: what is new, or all of it again when nothing is new.

        Raises ModelOff and HarnessError when no model can be asked.
        """
        if not self._model.is_on():
            raise ModelOff
        with self._lock:
            if home_id not in self._reading:
                self._waiting = [home_id, *(one for one in self._waiting if one != home_id)]
            self._problems.pop(home_id, None)
        self.wake()

    def wake(self) -> None:
        """Start to work, if there can be a home to read."""
        for one in self._workers:
            one.wake()

    def stop(self, home_id: int) -> None:
        with self._lock:
            self._waiting = [one for one in self._waiting if one != home_id]
            if stop := self._reading.get(home_id):
                stop.set()

    def progress(self, home_id: int) -> Progress:
        with self._lock:
            if home_id in self._reading:
                state = ReadingState.READING
            else:
                state = ReadingState.WAITING if home_id in self._waiting else ReadingState.IDLE
            return Progress(state, self._problems.get(home_id))

    @property
    def reading(self) -> tuple[int, ...]:
        """The homes that the model reads now."""
        with self._lock:
            return tuple(self._reading)

    @property
    def is_reading(self) -> bool:
        return bool(self._reading)

    @property
    def at_once(self) -> int:
        """How many homes the desk reads at the same time."""
        return len(self._workers)

    def set_at_once(self, homes: int) -> None:
        """Read this many homes at the same time, from now on. Homes that run end first."""
        with self._lock:
            if homes == len(self._workers):
                return
            if homes < len(self._workers):
                for one in self._workers[homes:]:
                    one.close()
                self._workers = self._workers[:homes]
            else:
                self._workers = [
                    *self._workers,
                    *(
                        Worker(f"readings-{number}", self._step)
                        for number in range(len(self._workers) + 1, homes + 1)
                    ),
                ]
        self.wake()

    def wait(self, seconds: float) -> None:
        """Wait until all is read. For tests."""
        for one in [*self._workers]:
            one.wait(seconds)

    def _step(self) -> bool:
        """Read one home. False when there is none."""
        stop = threading.Event()
        with self._lock:
            asked = self._waiting.pop(0) if self._waiting else None
            busy = (*self._reading, *self._waiting)
            if asked is not None:
                if asked in self._reading:
                    return True  # Another task reads it; the ask came twice.
                self._reading[asked] = stop
        if asked is not None:
            return self._finish(asked, is_asked=True, stop=stop)
        home_id = self._supplied(busy)
        if home_id is None:
            return False
        with self._lock:
            if home_id in self._reading or home_id in self._waiting:
                taken = True  # The user asked for it while we chose it; the ask reads it.
            else:
                self._reading[home_id] = stop
                taken = False
        if taken:
            if self.supply:
                self.supply.done(home_id, None)
            return True  # Take the next home.
        return self._finish(home_id, is_asked=False, stop=stop)

    def _finish(self, home_id: int, *, is_asked: bool, stop: threading.Event) -> bool:
        error = self._read(home_id, is_asked=is_asked, stop=stop)
        with self._lock:
            del self._reading[home_id]
            if error and not isinstance(error, Stopped):
                self._problems[home_id] = _problem_of(error)
        if not is_asked and self.supply:
            self.supply.done(home_id, error)
        return True

    def _supplied(self, busy: Collection[int]) -> int | None:
        try:
            return self.supply.next(busy) if self.supply else None
        except Exception:
            # The homes that the user asked for do not need the supply.
            logging.getLogger(__name__).exception("cannot choose a home to read")
            return None

    def _read(self, home_id: int, *, is_asked: bool, stop: threading.Event) -> Exception | None:
        """Read all the texts and the photos of one home together. Gives why it ended early.

        When the user asked and nothing needs it, the model reads all of the home again. Photos that we
        could not get stay out, and the reading names them, so that their absence is never "no".
        """

        def look(_: Event) -> None:
            if stop.is_set():
                raise Stopped

        try:
            home = self._homes.get(home_id)
            if home is None:
                return None
            facts = home_facts(home.home_type, self._questions.facts())
            listing, offered = self._photos.of_home(home)
            inputs = inputs_of(home, facts, offered)
            texts = inputs.texts
            if not texts and not offered:
                return None
            stored = self._home_readings.last(home.id)
            if not wants_reading(inputs, stored.reading if stored else None) and not is_asked:
                return None
            sights = photo_facts(home.home_type, facts)
            try:
                shown, missed = self._photos.shown(offered, sights, lambda: look(StillWorking()))
            except PhotosUnavailable:
                # The texts and the findings still say something; the photos wait for another reading.
                if not texts:
                    raise
                shown, missed = [], choose(offered, sights, self._photos.limit)
            models: list[str] = []

            def ask(question: Question, models: list[str] = models) -> Reply:
                reply = self._model.ask(Purpose.READING, question, READER_VERSIONS, report=look)
                models.append(reply.model)
                return reply

            found = read_home(
                texts,
                shown,
                inputs.findings,
                known_fields(home),
                corrections_of(home),
                facts,
                ask,
            )
            reading = HomeReading(
                at=self._clock(),
                model=models[-1],
                fingerprint=inputs.fingerprint,
                found=HomeFacts(
                    facts=found.facts,
                    parking=found.parking,
                    conflicts=found.conflicts,
                    unverified=tuple(sorted(found.unverified)),
                    questions=found.questions,
                    own_questions=found.own_questions,
                    not_real=found.not_real,
                ),
                texts=texts,
                sources=inputs.sources,
                photos=tuple(one.photo.url for one in shown),
                missed=tuple(one.url for one in missed),
                photo_source=listing.source if listing is not None else "",
                findings=inputs.findings,
            )
            self._home_readings.add(home.id, reading, found.attempts)
        except (Stopped, ModelOff, HarnessError, PhotosUnavailable) as error:
            return error
        except Exception as error:
            # The other homes that wait must still get their turn.
            logging.getLogger(__name__).exception("cannot read a home")
            return error
        return None


def _problem_of(error: Exception) -> Sentence:
    """Why a reading failed, as a sentence for the user."""
    if isinstance(error, ModelOff):
        return error.why
    if isinstance(error, (HarnessError, PhotosUnavailable)):
        return error.why
    return in_words(TextKey.ERROR_READING_FAULT, error)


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
    """The fields that help to understand the home. The address and the price do not."""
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
