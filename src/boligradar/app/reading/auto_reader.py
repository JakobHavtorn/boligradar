"""Chooses the next home to read by itself, for the searches that ask for it."""

from __future__ import annotations

import threading
from collections.abc import Callable, Collection, Iterator
from datetime import datetime, timedelta
from typing import NamedTuple

from boligradar.app.judging.assess import Assessor
from boligradar.app.reading.model_desk import ModelDesk, ModelOff
from boligradar.app.reading.photo_desk import PhotoDesk
from boligradar.app.reading.reading_desk import (
    Inputs,
    ReadingDesk,
    Stopped,
    inputs_of,
    wants_reading,
)
from boligradar.app.storage.home_reading_store import HomeReadingStore
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.reading_store import ReadingStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.app.work import AFTER_COLLECTING, Queue, in_words
from boligradar.extraction.harness import Fault, HarnessError
from boligradar.facts import home_facts
from boligradar.model import Home, Sentence, Status, TextKey, sentence
from boligradar.search.search import Search

_PAUSE = timedelta(hours=1)  # when we do not know when the model answers again
_MOST_FAILURES = 3  # in a row, and then the fault is probably not in the text of one home
_ONE_HOME = (Fault.BAD_REPLY, Fault.TIME_UP)  # faults that another home may not have

type _Texts = tuple[str, ...]
_COUNT_HOLDS = timedelta(seconds=30)


class Pause(NamedTuple):
    until: datetime
    reason: Sentence


class Unread(NamedTuple):
    """The homes of a search that a model has not read, or whose text changed. The best chance is first."""

    waiting: list[int]
    skipped: list[int]  # Their last reading failed, or the user stopped it. They wait for "Try now".


class _Counted(NamedTuple):
    """How many homes waited at a moment."""

    homes: int
    searches: dict[int, Search]
    at: datetime


class AutoReader:
    """Gives the desk homes to read, while it has nothing that the user asked for.

    Several homes can run at the same time, but each one is given to one worker only: the homes that
    run stay out until the desk says what became of them.
    """

    def __init__(
        self,
        homes: HomeStore,
        searches: SearchStore,
        assessor: Assessor,
        readings: ReadingStore,
        home_readings: HomeReadingStore,
        photos: PhotoDesk,
        questions: OwnQuestionStore,
        model: ModelDesk,
        desk: ReadingDesk,
        is_collecting: Callable[[], bool],
        per_day: int,  # homes. The setting, for as long as the page chose nothing.
        clock: Callable[[], datetime] = now,
    ) -> None:
        self._homes = homes
        self._searches = searches
        self._assessor = assessor
        self._readings = readings
        self._home_readings = home_readings
        self._photos = photos
        self._questions = questions
        self._model = model
        self._desk = desk
        self._is_collecting = is_collecting
        self._setting_per_day = per_day
        self._clock = clock
        self._lock = threading.Lock()  # one home at a time in the choice
        # The homes that we do not try again, with the inputs that they had. A home with new inputs counts
        # again.
        self._skipped: dict[int, str] = {}
        # Each home that we gave and that still runs, with the inputs that it had.
        self._given: dict[int, str] = {}
        self._failures = 0  # in a row
        self._pause: Pause | None = None
        self._counted: _Counted | None = None
        desk.supply = self

    def wake(self) -> None:
        """Something changed, so there can be a home to read."""
        self._desk.wake()

    @property
    def pause(self) -> Pause | None:
        if self._pause and self._pause.until <= self._clock():
            self._pause = None
        return self._pause

    def read_today(self) -> int:
        start = self._clock().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
        return self._readings.homes_since(start)

    @property
    def per_day(self) -> int:
        """How many homes the model may read by itself each day: what the user chose on the page, or else the
        setting. One press of the page adds this number to the limit of today."""
        chosen = self._readings.chosen_per_day()
        return self._setting_per_day if chosen is None else chosen

    def choose_per_day(self, homes: int) -> None:
        """The user chose on the page how many homes the model reads by itself each day. A higher number lets
        the desk read on at once."""
        self._readings.choose_per_day(homes)
        self.wake()

    @property
    def limit(self) -> int:
        """How many homes the model may read today."""
        return self.per_day + self._readings.more_on(self._clock().astimezone().date())

    def allow_more(self) -> None:
        """Raise the limit of today by one day more. Before the limit is reached, this adds nothing."""
        if self.read_today() < self.limit:
            return
        self._readings.allow_more(self._clock().astimezone().date(), self.per_day)
        self.wake()

    @property
    def at_once(self) -> int:
        """How many homes the model reads at the same time."""
        return self._desk.at_once

    def choose_at_once(self, homes: int) -> None:
        """Store how many homes the model reads at the same time, and read by it from now on."""
        self._readings.set_at_once(homes)
        self._desk.set_at_once(homes)

    def unread(self, search_id: int, search: Search) -> Unread:
        homes = [home for _, home in self._ranked(search_id, search)]
        return Unread(
            [home.id for home in homes if not self._is_skipped(home)],
            [home.id for home in homes if self._is_skipped(home)],
        )

    def queue(self) -> Queue:
        """The homes of all searches that wait, and why none of them is next.

        The page asks often, and to count them needs the score of every home. So a count holds for a moment.
        """
        searches = {key: search for key, search in self._searches.all().items() if search.reads_texts}
        if not searches or not self._is_on():
            return Queue()
        counted, now = self._counted, self._clock()
        if (
            counted is None
            or counted.searches != searches
            or not counted.at <= now < counted.at + _COUNT_HOLDS
        ):
            homes = {home for key, search in searches.items() for home in self.unread(key, search).waiting}
            counted = self._counted = _Counted(len(homes), searches, now)
        waiting = counted.homes
        if not waiting:
            return Queue()
        if self.pause:
            return Queue(waiting, self.pause.reason, self.pause.until)
        if self._is_collecting():
            return Queue(waiting, AFTER_COLLECTING)
        limit = self.limit
        reached = sentence(TextKey.REASON_DAY_LIMIT_HOMES, str(limit))
        return Queue(waiting, reached if self.read_today() >= limit else None)

    def next(self, busy: Collection[int] = ()) -> int | None:
        """The home to read now. None while something else comes first, or the limit of today is reached.

        The homes that run now (`busy`, beside those that we gave) stay out, so that no home is read
        twice. The homes that run count towards the limit of today, because their readings are on their
        way.
        """
        searches = {key: search for key, search in self._searches.all().items() if search.reads_texts}
        if not searches or self._is_collecting() or self.pause or not self._is_on():
            return None
        with self._lock:
            if self.read_today() + len(self._given) >= self.limit:
                return None
            ranked = [
                one
                for key, search in searches.items()
                for one in self._ranked(key, search)
                if one[1].id not in busy and one[1].id not in self._given and not self._is_skipped(one[1])
            ]
            if not ranked:
                return None
            _, home = max(ranked, key=lambda one: one[0])
            self._given[home.id] = self._inputs(home).fingerprint
            return home.id

    def done(self, home_id: int, error: Exception | None) -> None:
        """What became of a home that we gave."""
        with self._lock:
            given = self._given.pop(home_id, "")
            if error is None:
                self._failures = 0
                return
            if isinstance(error, ModelOff):
                return
            fault = error.fault if isinstance(error, HarnessError) else None
            # A fault without an explanation can come from the text too, so this home must not block the
            # others.
            if fault in (*_ONE_HOME, Fault.FAILED, None):
                self._skipped[home_id] = given
            if isinstance(error, Stopped):
                return
            self._failures += 1
            if fault in (*_ONE_HOME, None) and self._failures < _MOST_FAILURES:
                return
            until = error.until if isinstance(error, HarnessError) else None
            self._failures = 0
            self._pause = Pause(
                until or self._clock() + _PAUSE,
                getattr(error, "why", None) or in_words(TextKey.ERROR_READING_FAULT, error),
            )

    def resume(self) -> None:
        """The user asks again, so no earlier fault counts."""
        with self._lock:
            self._skipped.clear()
            self._pause = None
        self.wake()

    def _is_on(self) -> bool:
        try:
            return self._model.is_on()
        except HarnessError:
            return False

    def _is_skipped(self, home: Home) -> bool:
        return self._skipped.get(home.id) == self._inputs(home).fingerprint

    def _inputs(self, home: Home) -> Inputs:
        """The inputs of one reading of this home, as the desk would build them."""
        _, offered = self._photos.of_home(home)
        return inputs_of(home, home_facts(home.home_type, self._questions.facts()), offered)

    def _ranked(self, search_id: int, search: Search) -> Iterator[tuple[float, Home]]:
        """The homes that need a reading, by their best possible score. The plain score is low for one that
        we know little about."""
        homes = [home for home in self._homes.all() if home.status is Status.FOR_SALE]
        matches = self._assessor.evaluate(homes, search, search_id).matches
        facts = self._questions.facts()
        found = []
        for match in matches:
            home = match.subject.home
            _, offered = self._photos.of_home(home)
            inputs = inputs_of(home, home_facts(home.home_type, facts), offered)
            stored = self._home_readings.last(home.id)
            if wants_reading(inputs, stored.reading if stored else None):
                found.append((match.score.best if match.score else 0.0, home))
        # The sort keeps the order of the search for homes with the same score.
        return iter(sorted(found, key=lambda one: -one[0]))
