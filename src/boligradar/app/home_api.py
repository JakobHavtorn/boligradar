"""The endpoints for one home."""

from __future__ import annotations

from collections.abc import Collection
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from boligradar.app.assess import Assessor
from boligradar.app.choice_store import ChoiceStore
from boligradar.app.combine import allow_together, keep_apart
from boligradar.app.database import Database
from boligradar.app.home_store import HomeStore, now
from boligradar.app.house_view import HouseView, NearPlaceView, RelatedView
from boligradar.app.news import NewsDesk
from boligradar.app.note_store import Notes, NoteStore
from boligradar.app.rating_store import RatingStore
from boligradar.app.reading_desk import ReadingDesk
from boligradar.app.reading_store import ReadingStore
from boligradar.app.reading_view import ReadingView
from boligradar.app.sale_store import SaleStore
from boligradar.app.search_store import SearchStore
from boligradar.app.travel_desk import TravelDesk
from boligradar.app.travel_view import RouteView, TravelView
from boligradar.model import Point
from boligradar.travel.places import Place


class RatingBody(BaseModel):
    rating: Annotated[int, Field(ge=0, le=2)] | None  # None takes the rating back


class ChosenPlace(BaseModel):
    name: str
    point: Point


class ChoiceBody(BaseModel):
    chosen: ChosenPlace | None  # None lets Boligradar choose again


def home_routes(
    database: Database,
    searches: SearchStore,
    homes: HomeStore,
    ratings: RatingStore,
    notes: NoteStore,
    sales: SaleStore,
    assessor: Assessor,
    news: NewsDesk,
    travel: TravelDesk,
    choices: ChoiceStore,
    readings: ReadingStore,
    reader: ReadingDesk,
    people: Collection[str],
) -> APIRouter:
    routes = APIRouter(prefix="/api")

    @routes.get("/searches/{search_id}/homes/{home_id}")
    def get_home(search_id: int, home_id: int) -> HouseView:
        """A home as this search sees it, because the loan depends on the budget."""
        search, home = searches.get(search_id), homes.get(home_id)
        if search is None or home is None:
            raise HTTPException(404, "There is no such home.")
        related = {
            other.id: RelatedView.of(other, is_kept_apart=other_id in home.kept_apart)
            for other_id in (*home.possible_duplicates, *home.kept_apart)
            if (other := homes.get(other_id))
        }
        choice = choices.all(search_id).get(home.id, {})
        journeys = travel.look([home], search.travel, search_id, {home.id: choice})[home.id]
        explained = travel.explain(home, search.travel, choice)
        near = journeys.near
        [subject] = assessor.assess([home], search, search_id)
        read = readings.of_listings(one.id for one in home.listings)
        return HouseView.build(
            search,
            subject,
            assessor.costs(home, search),
            ratings.of_home(search_id, home.id),
            homes.snapshots(home.id),
            notes.get(home.id),
            sales.of_home(home.id),
            news.of(search_id).get(home.id, []),
            list(related.values()),
            []
            if isinstance(near, str)
            else NearPlaceView.all_of(near, travel.by_bike(home, near, search.travel)),
            explained and TravelView.of(search.travel, explained, choice),
            ReadingView.of(home, read, reader.progress(home.id)),
            is_calculating=journeys.follows,
        )

    @routes.get("/searches/{search_id}/homes/{home_id}/routes")
    def get_routes(search_id: int, home_id: int) -> list[RouteView]:
        """The ways of all trips, to draw them on the map."""
        search, home = searches.get(search_id), homes.get(home_id)
        if search is None or home is None:
            raise HTTPException(404, "There is no such home.")
        lines = travel.lines(home, search.travel, choices.all(search_id).get(home.id, {}))
        return [RouteView(mode=mode, points=points) for mode, points in lines]

    @routes.put("/searches/{search_id}/homes/{home_id}/places/{place:path}", status_code=204)
    def choose_place(search_id: int, home_id: int, place: str, body: ChoiceBody) -> None:
        """Use another place for this home than the one that Boligradar chooses."""
        search = searches.get(search_id)
        kinds = {one.name: one.kind for one in search.travel.places} if search else {}
        kind = kinds.get(place)
        if homes.get(home_id) is None or kind is None:
            raise HTTPException(404, "There is no such home or place.")
        chosen = Place(kind, body.chosen.name, body.chosen.point) if body.chosen else None
        choices.choose(search_id, home_id, place, chosen)

    @routes.put("/searches/{search_id}/homes/{home_id}/ratings/{person}", status_code=204)
    def rate_home(search_id: int, home_id: int, person: str, body: RatingBody) -> None:
        if searches.get(search_id) is None or homes.get(home_id) is None or person not in people:
            raise HTTPException(404, "There is no such home or person.")
        ratings.rate(search_id, home_id, person, body.rating)

    @routes.put("/homes/{home_id}/notes", status_code=204)
    def write_notes(home_id: int, body: Notes) -> None:
        if homes.get(home_id) is None:
            raise HTTPException(404, "There is no such home.")
        notes.save(home_id, body)

    @routes.put("/homes/{home_id}/apart", status_code=204)
    def separate_home(home_id: int) -> None:
        """The user says that this home is not the same as the homes that we combined it with."""
        if homes.get(home_id) is None:
            raise HTTPException(404, "There is no such home.")
        keep_apart(database, home_id, now)

    @routes.delete("/homes/{home_id}/apart", status_code=204)
    def allow_home(home_id: int) -> None:
        """Take that back. The addresses decide again."""
        allow_together(database, home_id, now)

    return routes
