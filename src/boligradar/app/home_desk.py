"""Puts together what the page of a home shows, from all stores and calculations."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from boligradar.app.assess import Assessor
from boligradar.app.assessment_store import AssessmentStore
from boligradar.app.choice_store import ChoiceStore
from boligradar.app.database import Database
from boligradar.app.document_desk import DocumentProgress
from boligradar.app.document_view import DocumentView
from boligradar.app.history import Change
from boligradar.app.home_store import HomeStore
from boligradar.app.house_view import HouseView, NearPlaceView, RelatedView
from boligradar.app.note_store import Notes, NoteStore
from boligradar.app.own_question_store import OwnQuestionStore
from boligradar.app.photo_desk import PhotoDesk
from boligradar.app.photo_files import PHOTOS_FOLDER, PhotoClient, PhotoFiles
from boligradar.app.photo_store import PhotoStore
from boligradar.app.photo_view import PhotosView
from boligradar.app.reading_desk import Progress, ReadingState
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
from boligradar.sources.polite import PoliteClient

_IDLE = Progress(ReadingState.IDLE, None)
_AT_REST = DocumentProgress()


@dataclass(frozen=True)
class HomeDesk:
    homes: HomeStore
    searches: SearchStore
    assessments: AssessmentStore
    notes: NoteStore
    sales: SaleStore
    choices: ChoiceStore
    readings: ReadingStore
    travel: TravelDesk
    assessor: Assessor
    questions: OwnQuestionStore
    photos: PhotoDesk

    @classmethod
    def of(
        cls,
        database: Database,
        settings: Settings,
        roads: Roads,
        photo_client: Callable[[str], PhotoClient] = PoliteClient,
    ) -> HomeDesk:
        """`photo_client` gets photos from one site."""
        homes, searches = HomeStore(database), SearchStore(database)
        assessments, choices = AssessmentStore(database), ChoiceStore(database)
        travel, questions = TravelDesk(roads), OwnQuestionStore(database)
        return cls(
            homes,
            searches,
            assessments,
            NoteStore(database),
            SaleStore(database),
            choices,
            ReadingStore(database),
            travel,
            Assessor(settings, assessments, homes, searches, travel, choices, questions),
            questions,
            PhotoDesk(
                PhotoStore(database),
                PhotoFiles(database.folder / PHOTOS_FOLDER, photo_client),
                settings.model.photos_per_home,
            ),
        )

    def view(
        self,
        home: Home,
        search: Search,
        search_id: int | None,
        news: Sequence[Change] = (),
        progress: Progress = _IDLE,
        document_progress: Callable[[int], DocumentProgress] = lambda _: _AT_REST,
    ) -> HouseView:
        """A home as this search sees it, because the loan depends on the budget.

        Without a `search_id`, nothing of the household is in it: no notes, assessments or chosen places.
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
        facts = self.questions.facts()
        return HouseView.build(
            search,
            subject,
            self.assessor.costs(home, search),
            self.assessments.of_home(search_id, home.id) if search_id is not None else [],
            self.homes.snapshots(home.id),
            self.notes.get(home.id) if search_id is not None else Notes(),
            self.sales.of_home(home.id),
            news,
            list(related.values()),
            []
            if isinstance(near, str)
            else NearPlaceView.all_of(near, self.travel.by_bike(home, near, search.travel)),
            explained and TravelView.of(search.travel, explained, choice),
            self.photos.store.of_home(home),
            ReadingView.of(home, read, progress, facts, PhotosView.of(home, self.photos, facts)),
            DocumentView.all_of(home, document_progress),
            is_calculating=journeys.follows,
        )
