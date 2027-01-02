"""The endpoints for one home."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from boligradar.app.collecting.combine import allow_together, keep_apart
from boligradar.app.home_page.home_desk import HomeDesk
from boligradar.app.home_page.house_view import HouseView
from boligradar.app.home_page.travel_view import RouteView
from boligradar.app.judging.news import NewsDesk
from boligradar.app.reading.document_desk import DocumentDesk
from boligradar.app.reading.reading_desk import ReadingDesk
from boligradar.app.storage.assessment_store import NewAssessment, Opinion
from boligradar.app.storage.database import Database
from boligradar.app.storage.home_store import now
from boligradar.app.storage.note_store import Notes
from boligradar.model import Point, TextKey, sentence
from boligradar.travel.places import Place


class ChosenPlace(BaseModel):
    name: str
    point: Point


class ChoiceBody(BaseModel):
    chosen: ChosenPlace | None  # None lets Boligradar choose again


def home_routes(
    database: Database,
    desk: HomeDesk,
    news: NewsDesk,
    reader: ReadingDesk,
    documents: DocumentDesk,
) -> APIRouter:
    routes = APIRouter(prefix="/api")
    searches, homes, travel, choices = desk.searches, desk.homes, desk.travel, desk.choices

    @routes.get("/searches/{search_id}/homes/{home_id}")
    def get_home(search_id: int, home_id: int) -> HouseView:
        """A home as this search sees it, because the loan depends on the budget."""
        search, home = searches.get(search_id), homes.get(home_id)
        if search is None or home is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_HOME))
        # A reading can end now. The home comes after the progress, so "idle" never shows the facts of before.
        progress = reader.progress(home.id)
        documents_at = {one.id: documents.progress(one.id) for one in home.documents}
        home = homes.get(home_id) or home
        changes = news.of(search_id).get(home.id, [])
        return desk.view(home, search, search_id, changes, progress, documents_at.__getitem__)

    @routes.get("/searches/{search_id}/homes/{home_id}/routes")
    def get_routes(search_id: int, home_id: int) -> list[RouteView]:
        """The ways of all trips, to draw them on the map."""
        search, home = searches.get(search_id), homes.get(home_id)
        if search is None or home is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_HOME))
        lines = travel.lines(home, search.travel, choices.all(search_id).get(home.id, {}))
        return [RouteView(mode=mode, points=points) for mode, points in lines]

    @routes.put("/searches/{search_id}/homes/{home_id}/places/{place:path}", status_code=204)
    def choose_place(search_id: int, home_id: int, place: str, body: ChoiceBody) -> None:
        """Use another place for this home than the one that Boligradar chooses."""
        search = searches.get(search_id)
        kinds = {one.name: one.kind for one in search.travel.places} if search else {}
        kind = kinds.get(place)
        if homes.get(home_id) is None or kind is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_HOME_OR_PLACE))
        chosen = Place(kind, body.chosen.name, body.chosen.point) if body.chosen else None
        choices.choose(search_id, home_id, place, chosen)

    @routes.post("/searches/{search_id}/homes/{home_id}/assessments", status_code=204)
    def add_assessment(search_id: int, home_id: int, body: NewAssessment) -> None:
        if searches.get(search_id) is None or homes.get(home_id) is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_HOME))
        desk.assessments.add(search_id, home_id, body)

    @routes.put("/assessments/{assessment_id}", status_code=204)
    def change_assessment(assessment_id: str, body: Opinion) -> None:
        if not desk.assessments.change(assessment_id, body):
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_ASSESSMENT))

    @routes.delete("/assessments/{assessment_id}", status_code=204)
    def remove_assessment(assessment_id: str) -> None:
        desk.assessments.remove(assessment_id)

    @routes.put("/homes/{home_id}/notes", status_code=204)
    def write_notes(home_id: int, body: Notes) -> None:
        if homes.get(home_id) is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_HOME))
        desk.notes.save(home_id, body)

    @routes.put("/homes/{home_id}/apart", status_code=204)
    def separate_home(home_id: int) -> None:
        """The user says that this home is not the same as the homes that we combined it with."""
        if homes.get(home_id) is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_HOME))
        keep_apart(database, home_id, now)

    @routes.delete("/homes/{home_id}/apart", status_code=204)
    def allow_home(home_id: int) -> None:
        """Take that back. The addresses decide again."""
        allow_together(database, home_id, now)

    return routes
