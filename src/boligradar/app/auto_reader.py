"""Chooses the next home to read by itself, for the searches that ask for it."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import datetime, timedelta
from typing import NamedTuple

from boligradar.app.assess import Assessor
from boligradar.app.home_store import HomeStore, now
from boligradar.app.model_desk import ModelDesk, ModelOff
from boligradar.app.own_question_store import OwnQuestionStore
from boligradar.app.photo_desk import PhotoDesk
from boligradar.app.reading_desk import ReadingDesk, to_read
from boligradar.app.reading_store import ReadingStore
from boligradar.app.search_store import SearchStore
from boligradar.extraction.harness import Fault, HarnessError
from boligradar.model import Status
from boligradar.search.search import Search

_PAUSE = timedelta(hours=1)  # when we do not know when the model answers again
_MOST_FAILURES = 3  # in a row, and then the fault is probably not in the text of one home
_ONE_HOME = (Fault.BAD_REPLY, Fault.TIME_UP)  # faults that another home may not have


class Pause(NamedTuple):
    until: datetime
    reason: str


class AutoReader:
    """Gives the desk homes to read, one at a time, while it has nothing that the user asked for."""

    def __init__(
        self,
        homes: HomeStore,
        searches: SearchStore,
        assessor: Assessor,
        readings: ReadingStore,
        photos: PhotoDesk,
        questions: OwnQuestionStore,
        model: ModelDesk,
        desk: ReadingDesk,
        is_collecting: Callable[[], bool],
        limit: int,  # homes each day
        clock: Callable[[], datetime] = now,
    ) -> None:
        self._homes = homes
        self._searches = searches
        self._assessor = assessor
        self._readings = readings
        self._photos = photos
        self._questions = questions
        self._model = model
        self._desk = desk
        self._is_collecting = is_collecting
        self.limit = limit
        self._clock = clock
        self._skipped: set[int] = set()  # homes that failed. They wait for the user, or for a restart.
        self._failures = 0  # in a row
        self._pause: Pause | None = None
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

    def waiting(self, search_id: int, search: Search) -> list[int]:
        """The homes of a search that a model has not read as they are now. The best chance is first.

        The best possible score decides, because the plain score is low for a home that we know little about.
        """
        return [home_id for _, home_id in self._ranked(search_id, search)]

    def next(self) -> int | None:
        """The home to read now. None while something else comes first, or the limit of today is reached."""
        searches = {key: search for key, search in self._searches.all().items() if search.reads_texts}
        if not searches or self._is_collecting() or self.pause or not self._is_on():
            return None
        if self.read_today() >= self.limit:
            return None
        ranked = [one for key, search in searches.items() for one in self._ranked(key, search)]
        return max(ranked, key=lambda one: one[0])[1] if ranked else None

    def done(self, home_id: int, error: Exception | None) -> None:
        """What became of a home that we gave."""
        if error is None:
            self._failures = 0
            return
        if isinstance(error, ModelOff):
            return
        self._failures += 1
        fault = error.fault if isinstance(error, HarnessError) else None
        if fault in _ONE_HOME or fault is None:
            self._skipped.add(home_id)
            if self._failures < _MOST_FAILURES:
                return
        until = error.until if isinstance(error, HarnessError) else None
        self._failures = 0
        self._pause = Pause(until or self._clock() + _PAUSE, str(error))

    def resume(self) -> None:
        """The user asks again, so no earlier fault counts."""
        self._skipped.clear()
        self._pause = None
        self.wake()

    def _is_on(self) -> bool:
        try:
            return self._model.is_on()
        except HarnessError:
            return False

    def _ranked(self, search_id: int, search: Search) -> Iterator[tuple[float, int]]:
        homes = [home for home in self._homes.all() if home.status is Status.FOR_SALE]
        matches = self._assessor.evaluate(homes, search, search_id).matches
        listing_ids = [listing.id for match in matches for listing in match.subject.home.listings]
        readings = self._readings.of_listings(listing_ids)
        facts = self._questions.facts()
        unseen = self._photos.unseen((match.subject.home for match in matches), facts)
        found = [
            (match.score.best if match.score else 0.0, match.subject.home.id)
            for match in matches
            if match.subject.home.id not in self._skipped
            and (match.subject.home.id in unseen or to_read(match.subject.home, readings, facts))
        ]
        # The sort keeps the order of the search for homes with the same score.
        return iter(sorted(found, key=lambda one: -one[0]))
