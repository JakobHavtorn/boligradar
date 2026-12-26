"""Finds what is new in a search since the user's last visit."""

from __future__ import annotations

from boligradar.app.assess import Assessor
from boligradar.app.database import Database
from boligradar.app.event_store import EventStore
from boligradar.app.history import Change, sum_up
from boligradar.app.home_store import HomeStore
from boligradar.search.evaluate import evaluate
from boligradar.search.search import Search

News = dict[int, list[Change]]
"""The changes that the user has not seen yet, by home."""


class NewsDesk:
    def __init__(self, database: Database, homes: HomeStore, assessor: Assessor) -> None:
        self._events = EventStore(database)
        self._homes = homes
        self._assessor = assessor

    def of(self, search_id: int) -> News:
        """The news for the search as it was at the last visit.

        A home that fits only because the user changed the search since then is no news.
        """
        visit = self._events.visit(search_id)
        if visit is None:
            return {}
        news = {
            home_id: shown
            for home_id, changes in self._events.since(visit.last_event).items()
            if (shown := sum_up(changes))
        }
        if not news:
            return {}
        changed = [home for home in self._homes.all() if home.id in news]
        fitting = evaluate(visit.search, self._assessor.assess(changed, visit.search, search_id)).matches
        return {match.subject.home.id: news[match.subject.home.id] for match in fitting}

    def mark_seen(self, search_id: int, search: Search) -> None:
        self._events.store_visit(search_id, search)

    def follow(self, search_id: int, search: Search) -> None:
        """The user changed the search. While there is unseen news, the last visit stays as it is."""
        if not self.of(search_id):
            self.mark_seen(search_id, search)
