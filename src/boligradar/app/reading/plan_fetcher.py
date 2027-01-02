"""Fetches the local plans at the homes that fit a search, one at a time in the background."""

from __future__ import annotations

import hashlib
import threading
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta
from pathlib import Path
from typing import NamedTuple, Protocol

from boligradar.app.judging.assess import Assessor
from boligradar.app.reading.document_desk import DocumentDesk
from boligradar.app.storage.database import Database
from boligradar.app.storage.document_files import NotReadable, has_text
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.plan_store import PlanStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.app.work import AFTER_COLLECTING, Queue, Worker, in_words
from boligradar.model import DocumentKind, Home, LocalPlan, Sentence, Status, TextKey, sentence, unkeyed
from boligradar.sources.base import FileRefused, PageMissing, SourceBlocked, SourceError
from boligradar.sources.local_plans import LEAST_PAUSE, is_plan_link

PLANS_FOLDER = "local-plans"  # One file for each plan. The homes have a name of their own for it.
_LOOK_EVERY = 60.0  # seconds, for a search that has changed
_REST = timedelta(hours=1)  # after the site did not answer


class PlanClient(Protocol):
    def fetch(self, url: str) -> bytes: ...


class Failed(NamedTuple):
    url: str
    problem: Sentence


class PlanProgress(NamedTuple):
    waiting: int = 0  # plans that we have not asked for
    is_fetching: bool = False
    is_stopped: bool = False  # by the user
    problem: Sentence | None = None  # why it does not continue
    fetched: int = 0
    without_text: int = 0  # of the fetched ones, those that are only pictures
    failed: tuple[Failed, ...] = ()


class _Wanted(NamedTuple):
    home: Home
    plan: LocalPlan
    url: str


class _Stopped(Exception):
    """The user stopped the fetching."""


class PlanFetcher:
    def __init__(
        self,
        database: Database,
        homes: HomeStore,
        searches: SearchStore,
        assessor: Assessor,
        documents: DocumentDesk,
        client: Callable[[Callable[[float], None]], PlanClient],
        is_collecting: Callable[[], bool],
        *,
        is_on: bool,
        clock: Callable[[], datetime] = now,
    ) -> None:
        """`client` makes a client from what it calls to wait. It sends nothing while `is_on` is not set."""
        self.is_on = is_on
        self._homes = homes
        self._searches = searches
        self._assessor = assessor
        self._documents = documents
        self._store = PlanStore(database)
        self._watch = database.watch()
        self._folder = database.folder / PLANS_FOLDER
        self._new_client = client
        self._client: PlanClient | None = None
        self._is_collecting = is_collecting
        self._clock = clock
        self._is_started = False
        self._is_asked = False  # to look, also when the data is the same
        self._stop = threading.Event()
        self._waiting = 0
        self._is_fetching = False
        self._problem: Sentence | None = None
        self._is_blocked = False  # The site refused us, so only the user starts it again.
        self._rests_until: datetime | None = None
        self._worker = Worker("local plans", self._step, on_fault=self._rest_after, every=_LOOK_EVERY)

    def start(self) -> None:
        """Work in the background from now on."""
        self._is_started = self.is_on
        self.wake()

    def close(self) -> None:
        self._worker.close()

    def _step(self) -> bool:
        is_asked, self._is_asked = self._is_asked, False
        if is_asked or self._watch.has_changed() or self._waiting:
            self.work()
        return False

    def _rest_after(self, error: Exception) -> None:
        self._pause(in_words(TextKey.ERROR_STOPPED_FAULT, error))

    def wake(self) -> None:
        """Something changed, so there can be a plan to fetch."""
        self._is_asked = True
        if self._is_started:
            self._worker.wake()

    def stop(self) -> None:
        """Until `resume`, or a new start of the program."""
        self._stop.set()

    def resume(self) -> None:
        """The user asks again, so no earlier fault counts."""
        self._stop.clear()
        self._store.forget_problems()
        self._client = None  # The old one remembers that the site refused it.
        self._is_blocked, self._rests_until, self._problem = False, None, None
        self.wake()

    def progress(self) -> PlanProgress:
        files = self._store.files().values()
        fetched = [one for one in files if one.problem is None]
        return PlanProgress(
            waiting=self._waiting,
            is_fetching=self._is_fetching,
            is_stopped=self._stop.is_set(),
            problem=self._problem,
            fetched=len(fetched),
            without_text=sum(not one.has_text for one in fetched),
            failed=tuple(Failed(one.url, one.problem) for one in files if one.problem),
        )

    def queue(self) -> Queue:
        """The files that wait, and why none of them is next."""
        waiting = self._waiting
        if self._stop.is_set():
            return Queue(waiting, sentence(TextKey.REASON_STOPPED) if waiting else None)
        if self._problem:
            return Queue(waiting, self._problem, None if self._is_blocked else self._rests_until)
        return Queue(waiting, AFTER_COLLECTING if waiting and self._is_collecting() else None)

    def work(self) -> None:
        """Fetch until nothing waits, or something stops it."""
        if not self.is_on:
            return
        try:
            while (url := self._next()) is not None:
                self._is_fetching = True
                self._fetch(url)
        except _Stopped:
            pass
        finally:
            self._is_fetching = False

    def _next(self) -> str | None:
        """The link to ask for now. Homes whose plan is here already get it on the way."""
        files, deliveries = self._store.files(), self._store.deliveries()
        waiting: dict[str, None] = {}
        for one in self._wanted():
            if any((home_id, one.url) in deliveries for home_id in _ids(one.home)):
                continue
            file = files.get(one.url)
            if file and file.problem:
                continue
            if file and self._path(one.url).exists():
                self._deliver(one)
            else:
                waiting[one.url] = None
        self._waiting = len(waiting)
        if self._stop.is_set() or self._is_blocked or self._is_collecting() or not waiting:
            return None
        if self._rests_until and self._clock() < self._rests_until:
            return None
        return next(iter(waiting))

    def _wanted(self) -> Iterator[_Wanted]:
        """The adopted plans at each home for sale that fits the limits of a search."""
        homes = [home for home in self._homes.all() if home.status is Status.FOR_SALE]
        seen = set()
        for search_id, search in self._searches.all().items():
            for match in self._assessor.evaluate(homes, search, search_id).matches:
                home = match.subject.home
                if home.id in seen:
                    continue
                seen.add(home.id)
                for plan in _adopted(home):
                    if plan.url and is_plan_link(plan.url):
                        yield _Wanted(home, plan, plan.url)

    def _fetch(self, url: str) -> None:
        if self._client is None:
            self._client = self._new_client(self._sleep)
            self._keep_distance()
        try:
            data = self._client.fetch(url)
            text = has_text(data)
        except (PageMissing, FileRefused, NotReadable) as error:
            problem = error.why if isinstance(error, NotReadable) else unkeyed(str(error))
            self._store.save(url, self._clock(), problem)
            return
        except SourceBlocked as error:
            self._is_blocked, self._problem = True, unkeyed(str(error))
            return
        except SourceError as error:
            self._pause(unkeyed(str(error)))
            return
        self._folder.mkdir(parents=True, exist_ok=True)
        # Under its own name only when it is whole.
        half = self._path(url).with_suffix(".half")
        half.write_bytes(data)
        half.replace(self._path(url))
        self._store.save(url, self._clock(), has_text=text)
        self._problem = None

    def _pause(self, problem: Sentence) -> None:
        self._problem = problem
        self._rests_until = self._clock() + _REST

    def _keep_distance(self) -> None:
        """The program may have asked for another plan just before it was started again."""
        last = max((one.at for one in self._store.files().values()), default=None)
        if last and (gone := (self._clock() - last).total_seconds()) < LEAST_PAUSE + 1:
            self._sleep(LEAST_PAUSE + 1 - max(gone, 0))  # The stored time has no parts of a second.

    def _sleep(self, seconds: float) -> None:
        if self._stop.wait(seconds):
            raise _Stopped

    def _deliver(self, wanted: _Wanted) -> None:
        home, plan, url = wanted
        name = plan.name if plan.number == plan.name else f"{plan.number} {plan.name}"
        self._documents.add(home.id, DocumentKind.PLAN, name[:200], self._path(url), url)
        self._store.deliver(home.id, url)
        # A plan that no longer holds here would mislead.
        now_here = {one.url for one in _adopted(home)}
        for document in home.documents:
            if document.url and document.url not in now_here:
                self._documents.delete(document.id)

    def _path(self, url: str) -> Path:
        """Named after the link, because a number means another plan after the user went back to a backup."""
        return self._folder / f"{hashlib.sha256(url.encode()).hexdigest()}.pdf"


def _adopted(home: Home) -> tuple[LocalPlan, ...]:
    plans = home.surroundings.plans
    return plans.found.adopted if plans and plans.found else ()


def _ids(home: Home) -> set[int]:
    """Its own id, and those of the stored homes that are combined with it."""
    return {home.id, *(listing.home_id for listing in home.listings)}
