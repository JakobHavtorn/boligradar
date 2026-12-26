"""The endpoints for one home."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from boligradar.app.assess import assess, costs_of
from boligradar.app.database import Database
from boligradar.app.home_store import HomeStore
from boligradar.app.house_view import HouseView
from boligradar.app.note_store import Notes, NoteStore
from boligradar.app.rating_store import RatingStore
from boligradar.app.search_store import SearchStore
from boligradar.app.settings import Settings


class RatingBody(BaseModel):
    rating: Annotated[int, Field(ge=0, le=2)] | None
    """None takes the rating back."""


def home_routes(database: Database, homes: HomeStore, settings: Settings) -> APIRouter:
    routes = APIRouter(prefix="/api")
    searches, ratings, notes = (
        SearchStore(database),
        RatingStore(database, settings.people),
        NoteStore(database),
    )

    @routes.get("/searches/{search_id}/homes/{home_id}")
    def get_home(search_id: int, home_id: int) -> HouseView:
        """A home as this search sees it, because the loan depends on the budget."""
        search, home = searches.get(search_id), homes.get(home_id)
        if search is None or home is None:
            raise HTTPException(404, "There is no such home.")
        today = date.today()
        return HouseView.build(
            search,
            assess(home, search.budget, settings, today, ratings.averages(search_id).get(home_id)),
            costs_of(home, search.budget, settings, today),
            ratings.of_home(search_id, home_id),
            homes.snapshots(home_id),
            notes.get(home_id),
        )

    @routes.put("/searches/{search_id}/homes/{home_id}/ratings/{person}", status_code=204)
    def rate_home(search_id: int, home_id: int, person: str, body: RatingBody) -> None:
        if searches.get(search_id) is None or homes.get(home_id) is None or person not in settings.people:
            raise HTTPException(404, "There is no such home or person.")
        ratings.rate(search_id, home_id, person, body.rating)

    @routes.put("/homes/{home_id}/notes", status_code=204)
    def write_notes(home_id: int, body: Notes) -> None:
        if homes.get(home_id) is None:
            raise HTTPException(404, "There is no such home.")
        notes.save(home_id, body)

    return routes
