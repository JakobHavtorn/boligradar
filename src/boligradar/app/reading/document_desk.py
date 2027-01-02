"""Adds documents to a home, and reads them with the model in the background."""

from __future__ import annotations

import hashlib
import json
import threading
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

from boligradar.app.reading.model_desk import ModelDesk, ModelOff, Purpose
from boligradar.app.reading.reading_desk import known_fields, known_type
from boligradar.app.storage.document_files import DocumentFiles, NotReadable, count_pages, first_page_text
from boligradar.app.storage.document_store import DocumentStore, ReportAbout
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.reading_store import Versions
from boligradar.app.work import Task, Tasks, in_words
from boligradar.documents import DOCUMENT_TYPES, DocumentType, label_of
from boligradar.extraction.documents import PROMPT_VERSION, SCHEMA_VERSION, read_document
from boligradar.extraction.harness import Event, HarnessError, Picture, Question, Reply
from boligradar.model import (
    REPORTS,
    DocumentKind,
    DocumentReading,
    Home,
    HomeDocument,
    Language,
    PlanRules,
    ReportPart,
    Sentence,
    TextKey,
    in_english,
)
from boligradar.reports import NO_PERIOD, Period, read_first_page

_VERSIONS = Versions(PROMPT_VERSION, SCHEMA_VERSION)
_TIMEOUT = 300


class DocumentProgress(NamedTuple):
    is_reading: bool = False
    pages: int = 0  # that the model has read by now
    problem: Sentence | None = None  # why the last reading failed


_AT_REST = DocumentProgress()


class DocumentStopped(Exception):
    """The user stopped the reading, or removed the document."""


class DocumentDesk:
    def __init__(
        self,
        homes: HomeStore,
        store: DocumentStore,
        files: DocumentFiles,
        model: ModelDesk,
        clock: Callable[[], datetime] = now,
        language: Callable[[], Language | None] = lambda: None,
    ) -> None:
        self.files = files
        self._homes = homes
        self._store = store
        self._model = model
        self._clock = clock
        self._language = language  # the chosen one, read for each reading
        self._lock = threading.Lock()
        self._readings = Tasks[int]("documents")
        self._progress: dict[int, DocumentProgress] = {}

    def add(
        self,
        home_id: int,
        kind: DocumentKind,
        name: str,
        data: bytes | Path,
        url: str | None = None,
        part: ReportPart | None = None,
    ) -> int:
        """Keep the file on this computer, and send nothing. Raises NotReadable.

        `url` says where the tool fetched it, when the user did not add it. `part` is for the report of an
        apartment. Code reads the period of a report on its page 1.
        """
        document_id = self._store.add(
            home_id, kind, name, count_pages(data), self._clock(), url, ReportAbout(_period(kind, data), part)
        )
        try:
            self.files.save(document_id, data)
        except OSError:
            self._store.delete(document_id)
            raise
        return document_id

    def delete(self, document_id: int) -> None:
        self.stop(document_id)
        self._store.delete(document_id)
        self.files.delete(document_id)
        with self._lock:
            self._progress.pop(document_id, None)

    def find(self, document_id: int) -> tuple[Home, HomeDocument] | None:
        home_id = self._store.home_of(document_id)
        home = self._homes.get(home_id) if home_id is not None else None
        return next(((home, one) for one in home.documents if one.id == document_id), None) if home else None

    def progress(self, document_id: int) -> DocumentProgress:
        with self._lock:
            return self._progress.get(document_id, _AT_REST)

    def reading(self) -> dict[int, int]:
        """The documents that the model reads now, and how many pages of each it has read."""
        with self._lock:
            return {one: self._progress.get(one, _AT_REST).pages for one in self._readings.running()}

    def read(self, document_id: int, *, has_pictures: bool) -> None:
        """Start to read. `has_pictures` allows pictures of the pages, where the text does not help.

        Raises LookupError, and ModelOff or HarnessError when no model can be asked.
        """
        found = self.find(document_id)
        if found is None:
            raise LookupError("There is no such document.")
        if not self._model.is_on():
            raise ModelOff
        if task := self._claim(document_id):

            def work() -> None:
                self._work(task, *found, has_pictures)

            task.start(work, lambda error: self._fail(document_id, error))

    def read_now(self, document_id: int) -> Exception | None:
        """Read the text in this thread. Gives why it ended early."""
        found = self.find(document_id)
        task = self._claim(document_id) if found else None
        if found is None or task is None:
            return DocumentStopped()  # The document is gone, or the user has just started to read it.
        ended: Exception | None = None

        def work() -> None:
            nonlocal ended
            ended = self._work(task, *found, False)

        def fail(error: Exception) -> None:
            nonlocal ended
            ended = error
            self._fail(document_id, error)

        task.run(work, fail)
        return ended

    def take_over(self, document_id: int, reading: DocumentReading) -> None:
        """Store what a model read in the same file for another home."""
        self._store.add_reading(document_id, reading)

    def _claim(self, document_id: int) -> Task[int] | None:
        """None while a reading of it runs."""
        task = self._readings.claim(document_id)
        if task:
            self._set(document_id, DocumentProgress(is_reading=True))
        return task

    def _set(self, document_id: int, progress: DocumentProgress) -> None:
        with self._lock:
            self._progress[document_id] = progress

    def _fail(self, document_id: int, error: Exception) -> None:
        self._set(document_id, DocumentProgress(problem=in_words(TextKey.ERROR_DOCUMENT_FAULT, error)))

    def stop(self, document_id: int) -> None:
        self._readings.stop(document_id)

    def wait(self, seconds: float) -> None:
        """Until all is read. For tests."""
        self._readings.wait(seconds)

    def _work(
        self, task: Task[int], home: Home, document: HomeDocument, has_pictures: bool
    ) -> Exception | None:
        """Gives why it ended early."""
        problem: Sentence | None = None
        ended: Exception | None = None
        try:
            self._read(home, document, has_pictures, task)
        except DocumentStopped as error:
            ended = error
        except (ModelOff, HarnessError, NotReadable) as error:
            problem, ended = error.why, error
        self._set(document.id, DocumentProgress(problem=problem))
        return ended

    def _read(self, home: Home, document: HomeDocument, has_pictures: bool, task: Task[int]) -> None:
        model = ""

        def look(_: Event | None = None) -> None:
            if task.is_stopped:
                raise DocumentStopped

        def ask(question: Question) -> Reply:
            nonlocal model
            reply = self._model.ask(Purpose.DOCUMENTS, question, _VERSIONS, _TIMEOUT, look)
            model = reply.model
            return reply

        def draw(page: int) -> Picture:
            look()
            return self.files.draw(document.id, page)

        def report(pages: int) -> None:
            self._set(document.id, DocumentProgress(is_reading=True, pages=pages))

        pages = self.files.pages(document.id)
        type_, known = _asked(home, document.kind)
        asked_in = self._language()
        found = read_document(type_, pages, known, ask, draw if has_pictures else None, report, asked_in)
        look()
        self._store.add_reading(
            document.id,
            DocumentReading(
                at=self._clock(),
                model=model,
                has_pictures=has_pictures,
                findings=found.findings,
                unread=found.unread,
                unproven=found.unproven,
                context=context_of(home, document.kind, asked_in),
            ),
        )


def context_of(home: Home, kind: DocumentKind, language: Language | None = None) -> str:
    """A hash of all that we ask about a document of this home, without the document.

    The language counts, because it decides the language of the remarks.
    """
    type_, known = _asked(home, kind)
    topics = [(label_of(one, language), one.ask) for one in type_.topics]
    asked = json.dumps([*_VERSIONS, in_english(type_.label), type_.ask, topics, known, str(language)])
    return hashlib.sha256(asked.encode()).hexdigest()


def _asked(home: Home, kind: DocumentKind) -> tuple[DocumentType, str]:
    """What to look for in a document of this home, and what helps the model to understand it."""
    type_ = DOCUMENT_TYPES[kind]
    if kind is not DocumentKind.PLAN:
        return type_, known_fields(home)
    # Its size and age say nothing about the rules, and homes with the same rules can share a reading.
    lines = [known_type(home)]
    plans = home.surroundings.plans
    adopted = plans.found.adopted if plans and plans.found else ()
    if not adopted:
        return type_, lines[0]
    lines += [
        f"it lies in part {plan.rules.part} of plan {plan.number}, so the rules of other parts do not count"
        for plan in adopted
        if plan.rules and plan.rules.part
    ]
    # The page shows these numbers from the register. They can be those of another part or use.
    known_numbers = {
        topic
        for topic, name in (("Share of the plot", "share"), ("Floors", "floors"), ("Height", "height"))
        if all(plan.rules and _is_settled(plan.rules, name) for plan in adopted)
    }
    topics = tuple(one for one in type_.topics if one.label not in known_numbers)
    return type_._replace(topics=topics), "\n".join(lines)


def _is_settled(rules: PlanRules, name: str) -> bool:
    """Whether the register has this number, and has it for the part and the use of the home."""
    return getattr(rules, name) is not None and not (rules.is_part_unknown or rules.differs_by_use)


def _period(kind: DocumentKind, data: bytes | Path) -> Period:
    """The period on page 1 of a report. A page that we cannot read gives none."""
    if kind not in REPORTS:
        return NO_PERIOD
    try:
        return read_first_page(first_page_text(data)).period
    except NotReadable:
        return NO_PERIOD
