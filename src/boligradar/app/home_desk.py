"""Puts together what the page of a home shows, from all stores and calculations."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from boligradar.app.assess import Assessor
from boligradar.app.choice_store import ChoiceStore
from boligradar.app.database import Database
from boligradar.app.history import Change
from boligradar.app.home_store import HomeStore
from boligradar.app.house_view import HouseView, NearPlaceView, RelatedView
from boligradar.app.note_store import Notes, NoteStore
from boligradar.app.own_question_store import OwnQuestionStore
from boligradar.app.rating_store import RatingStore
from boligradar.app.reading_desk import Progress, State
from boligradar.app.reading_store import ReadingStore
from boligradar.app.reading_view import ReadingView
from boligradar.app.road_store import Roads
from boligradar.app.sale_store import SaleStore
from boligradar.app.search_store import SearchStore
from boligradar.app.settings import Settings
from boligradar.app.travel_desk import TravelDesk
from boligradar.app.travel_view import TravelView
from boligradar.model import Home
from boligradar.search.search import Search

_IDLE = Progress(State.IDLE, None)


@dataclass(frozen=True)
class HomeDesk:
    homes: HomeStore
    searches: SearchStore
    ratings: RatingStore
    notes: NoteStore
    sales: SaleStore
    choices: ChoiceStore
    readings: ReadingStore
    travel: TravelDesk
    assessor: Assessor
    questions: OwnQuestionStore

    @classmethod
    def of(cls, database: Database, settings: Settings, roads: Roads) -> HomeDesk:
        homes, searches = HomeStore(database), SearchStore(database)
        ratings, choices = RatingStore(database, settings.people), ChoiceStore(database)
        travel, questions = TravelDesk(roads), OwnQuestionStore(database)
        return cls(
            homes,
            searches,
            ratings,
            NoteStore(database),
            SaleStore(database),
            choices,
            ReadingStore(database),
            travel,
            Assessor(settings, ratings, homes, searches, travel, choices, questions),
            questions,
        )

    def view(
        self,
        home: Home,
        search: Search,
        search_id: int | None,
        news: Sequence[Change] = (),
        progress: Progress = _IDLE,
    ) -> HouseView:
        """A home as this search sees it, because the loan depends on the budget.

        Without a `search_id`, nothing of the household is in it: no notes, ratings or chosen places.
        """
        related = {
            other.id: RelatedView.of(other, is_kept_apart=other_id in home.kept_apart)
            for other_id in (*home.possible_duplicates, *home.kept_apart)
            if (other := self.homes.get(other_id))
        }
        choice = self.choices.all(search_id).get(home.id, {}) if search_id is not None else {}
        journeys = self.travel.look([home], search.travel, search_id, {home.id: choice})[home.id]
        explained = self.travel.explain(home, search.travel, choice)
        near = journeys.near
        [subject] = self.assessor.assess([home], search, search_id)
        read = self.readings.of_listings(one.id for one in home.listings)
        return HouseView.build(
            search,
            subject,
            self.assessor.costs(home, search),
            self.ratings.of_home(search_id, home.id) if search_id is not None else {},
            self.homes.snapshots(home.id),
            self.notes.get(home.id) if search_id is not None else Notes(),
            self.sales.of_home(home.id),
            news,
            list(related.values()),
            []
            if isinstance(near, str)
            else NearPlaceView.all_of(near, self.travel.by_bike(home, near, search.travel)),
            explained and TravelView.of(search.travel, explained, choice),
            ReadingView.of(home, read, progress, self.questions.facts()),
            is_calculating=journeys.follows,
        )
