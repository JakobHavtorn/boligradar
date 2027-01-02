"""Puts together what the page of a home shows, from all stores and calculations."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from boligradar.app.home_page.document_view import DocumentView
from boligradar.app.home_page.house_view import HouseView, NearPlaceView, RelatedView
from boligradar.app.home_page.reading_view import ReadingView
from boligradar.app.home_page.travel_view import TravelView
from boligradar.app.judging.assess import Assessor
from boligradar.app.judging.travel_desk import TravelDesk
from boligradar.app.reading.document_desk import DocumentProgress
from boligradar.app.reading.photo_desk import PhotoDesk
from boligradar.app.reading.reading_desk import Progress, ReadingState
from boligradar.app.storage.assessment_store import AssessmentStore
from boligradar.app.storage.choice_store import ChoiceStore
from boligradar.app.storage.database import Database
from boligradar.app.storage.history import Change
from boligradar.app.storage.home_reading_store import HomeReadingStore
from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.note_store import Notes, NoteStore
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.photo_files import PHOTOS_FOLDER, PhotoClient, PhotoFiles
from boligradar.app.storage.photo_store import PhotoStore
from boligradar.app.storage.road_store import Roads
from boligradar.app.storage.sale_store import SaleStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.app.storage.settings import Settings
from boligradar.model import Home, Sentence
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
    readings: HomeReadingStore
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
            HomeReadingStore(database),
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
        readings = self.readings.all_of(home.id)
        facts = self.questions.facts()
        _, offered = self.photos.of_home(home)
        urls = {one.url for one in offered}
        if readings:
            urls |= set(readings[-1].reading.photos) | set(readings[-1].reading.missed)
        captions = {
            one.url: one.caption
            for some in self.photos.store.of_listings(one.id for one in home.listings).values()
            for one in some
        }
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
            if isinstance(near, Sentence)
            else NearPlaceView.all_of(near, self.travel.by_bike(home, near, search.travel)),
            explained and TravelView.of(search.travel, explained, choice),
            self.photos.store.of_home(home),
            ReadingView.of(
                home,
                readings,
                progress,
                facts,
                offered,
                self.photos.files.paths_of(urls),
                captions,
            ),
            DocumentView.all_of(home, document_progress),
            is_calculating=journeys.follows,
        )
