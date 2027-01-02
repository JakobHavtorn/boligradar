"""Lets the model read the documents of homes by itself, one at a time in the background."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import datetime, timedelta

from boligradar.app.reading.document_desk import DocumentDesk, context_of
from boligradar.app.reading.model_desk import ModelDesk, ModelOff
from boligradar.app.storage.database import Database
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.work import Queue, Worker, in_words
from boligradar.extraction.harness import Fault, HarnessError
from boligradar.model import (
    DocumentKind,
    DocumentReading,
    Home,
    HomeDocument,
    Language,
    Sentence,
    Status,
    TextKey,
    sentence,
)

_LOOK_EVERY = 3.0  # seconds, for a document that is new or a model that is on now
_PAUSE = timedelta(hours=1)  # when we do not know when the model answers again
_NOT_OF_ONE = (Fault.LIMIT_REACHED, Fault.SIGNED_OUT, Fault.MISSING_PROGRAM)  # faults of no single document

type _Pair = tuple[Home, HomeDocument]


class DocumentReader:
    """What the user added comes first. It sends the text only, because pictures need a press.

    Homes with the same local plan share a reading, when the same rules count for them.
    """

    def __init__(
        self,
        database: Database,
        homes: HomeStore,
        desk: DocumentDesk,
        model: ModelDesk,
        limit: int,  # fetched documents each day. Those of the user have none.
        clock: Callable[[], datetime] = now,
        language: Callable[[], Language | None] = lambda: None,
    ) -> None:
        self._watch = database.watch()
        self._homes = homes
        self._desk = desk
        self._model = model
        self._limit = limit
        self._clock = clock
        self._language = language  # the chosen one, read for each look at what needs reading
        self._skipped: set[int] = (
            set()
        )  # Their reading failed, or the user stopped it. The button still works.
        self._rests_until: datetime | None = None
        self._problem: Sentence | None = None  # why it rests
        self._waiting = 0  # documents, without the one that it reads now
        self._has_reached_limit = False
        self._is_waiting = True  # whether there can be a document to read without a change of the data
        self._worker = Worker("documents", self._step, on_fault=self._rest_after, every=_LOOK_EVERY)

    def start(self) -> None:
        """Work in the background from now on."""
        self._worker.wake()

    def close(self) -> None:
        self._worker.close()

    def _step(self) -> bool:
        if self._watch.has_changed() or self._is_waiting:
            self.work()
        return False

    def _rest_after(self, error: Exception) -> None:
        self._problem = in_words(TextKey.ERROR_STOPPED_FAULT, error)
        self._rests_until = self._clock() + _PAUSE

    def queue(self) -> Queue:
        """The documents that wait, and why none of them is next."""
        if not self._is_on():
            return Queue()
        if self._is_resting():
            return Queue(self._waiting, self._problem, self._rests_until)
        reached = sentence(TextKey.REASON_DAY_LIMIT_DOCUMENTS, str(self._limit))
        return Queue(self._waiting, reached if self._waiting and self._has_reached_limit else None)

    def work(self) -> None:
        """Read until nothing waits, or something stops it."""
        while self._read_next():
            pass

    def _read_next(self) -> bool:
        """Whether to continue."""
        fetched, added = [], []
        for home in self._homes.all():
            for one in home.documents:
                if not one.url:
                    added.append((home, one))
                elif home.status is Status.FOR_SALE:
                    fetched.append((home, one))
        waiting = [pair for pair in (*added, *fetched) if self._must_read(*pair)]
        self._is_waiting = bool(waiting)
        for home, one in waiting:
            if known := _known(fetched, one, context_of(home, one.kind, self._language())):
                self._desk.take_over(one.id, known)
                return True
        self._waiting = len(waiting)
        self._has_reached_limit = self._read_today(fetched) >= self._limit
        if self._has_reached_limit:
            waiting = [(home, one) for home, one in waiting if not one.url]
        if not waiting or self._is_resting() or not self._is_on():
            return False
        _, document = waiting[0]
        self._waiting -= 1
        goes_on = self._goes_on_after(document.id, self._desk.read_now(document.id))
        if not goes_on:
            self._waiting += 1
        return goes_on

    def _must_read(self, home: Home, document: HomeDocument) -> bool:
        if document.id in self._skipped:
            return False
        if document.reading is None:
            return True
        # The rules that count for a home can change. A reading with pictures has more, so it stays.
        if document.kind is not DocumentKind.PLAN or document.reading.has_pictures:
            return False
        return not _is_read(document, context_of(home, document.kind, self._language()))

    def _goes_on_after(self, document_id: int, error: Exception | None) -> bool:
        if error is None:
            return True
        if isinstance(error, ModelOff):
            return False
        if isinstance(error, HarnessError) and error.fault in _NOT_OF_ONE:
            self._rests_until, self._problem = error.until or self._clock() + _PAUSE, error.why
            return False
        self._skipped.add(document_id)
        return True

    def _is_resting(self) -> bool:
        return self._rests_until is not None and self._clock() < self._rests_until

    def _read_today(self, fetched: Sequence[_Pair]) -> int:
        """The readings of today. Homes that share one count once."""
        start = self._clock().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
        return len({one.reading.at for _, one in fetched if one.reading and one.reading.at >= start})

    def _is_on(self) -> bool:
        try:
            return self._model.is_on()
        except HarnessError:
            return False


def _is_read(document: HomeDocument, context: str) -> bool:
    return document.reading is not None and document.reading.context == context


def _known(fetched: Sequence[_Pair], document: HomeDocument, context: str) -> DocumentReading | None:
    """What a model read in the same file for another home."""
    same = (one for _, one in fetched if one.url == document.url and _is_read(one, context))
    return next((one.reading for one in same), None)
