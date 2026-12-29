"""The endpoints for one home."""

from __future__ import annotations

from collections.abc import Collection
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from boligradar.app.assess import Assessor
from boligradar.app.combine import allow_together, keep_apart
from boligradar.app.database import Database
from boligradar.app.home_store import HomeStore, now
from boligradar.app.house_view import HouseView, NearPlaceView, RelatedView
from boligradar.app.news import NewsDesk
from boligradar.app.note_store import Notes, NoteStore
from boligradar.app.rating_store import RatingStore
from boligradar.app.sale_store import SaleStore
from boligradar.app.search_store import SearchStore
from boligradar.app.travel_desk import TravelDesk


class RatingBody(BaseModel):
    rating: Annotated[int, Field(ge=0, le=2)] | None  # None takes the rating back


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
        journeys = travel.look([home], search.travel, search_id)[home.id]
        near = journeys.near
        [subject] = assessor.assess([home], search, search_id)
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
            is_calculating=journeys.follows,
        )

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
