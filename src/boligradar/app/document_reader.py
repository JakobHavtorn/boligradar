"""Lets the model read the documents of homes by itself, one at a time in the background."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta

from boligradar.app.database import Database
from boligradar.app.document_desk import DocumentDesk, context_of
from boligradar.app.home_store import HomeStore, now
from boligradar.app.model_desk import ModelDesk, ModelOff
from boligradar.extraction.harness import Fault, HarnessError
from boligradar.model import DocumentKind, DocumentReading, Home, HomeDocument, Status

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
    ) -> None:
        self._watch = database.watch()
        self._homes = homes
        self._desk = desk
        self._model = model
        self._limit = limit
        self._clock = clock
        self._skipped: set[int] = (
            set()
        )  # Their reading failed, or the user stopped it. The button still works.
        self._rests_until: datetime | None = None
        self._is_waiting = True  # whether there can be a document to read without a change of the data

    def start(self) -> None:
        """Work in the background from now on."""

        def work() -> None:
            pause = threading.Event()
            while True:
                if self._watch.has_changed() or self._is_waiting:
                    self.work()
                pause.wait(_LOOK_EVERY)

        threading.Thread(target=work, name="document readings", daemon=True).start()

    def work(self) -> None:
        """Read until nothing waits, or something stops it."""
        try:
            while self._read_next():
                pass
        except Exception:
            # Without this, the thread would end, and nobody would know.
            logging.getLogger(__name__).exception("cannot read documents")
            self._rests_until = self._clock() + _PAUSE

    def _read_next(self) -> bool:
        """Whether to go on."""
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
            if known := _known(fetched, one, context_of(home, one.kind)):
                self._desk.take_over(one.id, known)
                return True
        if self._read_today(fetched) >= self._limit:
            waiting = [(home, one) for home, one in waiting if not one.url]
        if not waiting or self._is_resting() or not self._is_on():
            return False
        _, document = waiting[0]
        return self._goes_on_after(document.id, self._desk.read_now(document.id))

    def _must_read(self, home: Home, document: HomeDocument) -> bool:
        if document.id in self._skipped:
            return False
        if document.reading is None:
            return True
        # The rules that count for a home can change. A reading with pictures has more, so it stays.
        if document.kind is not DocumentKind.PLAN or document.reading.has_pictures:
            return False
        return not _is_read(document, context_of(home, document.kind))

    def _goes_on_after(self, document_id: int, error: Exception | None) -> bool:
        if error is None:
            return True
        if isinstance(error, ModelOff):
            return False
        if isinstance(error, HarnessError) and error.fault in _NOT_OF_ONE:
            self._rests_until = error.until or self._clock() + _PAUSE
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
