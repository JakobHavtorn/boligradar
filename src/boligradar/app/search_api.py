"""The endpoints for searches."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from boligradar.app.assess import assess, costs_of
from boligradar.app.collector import Collector
from boligradar.app.database import Database
from boligradar.app.home_store import HomeStore
from boligradar.app.rating_store import RatingStore
from boligradar.app.search_store import SearchStore
from boligradar.app.settings import Settings
from boligradar.app.views import CatalogueView, EvaluationView, HouseView, SearchView
from boligradar.model import Status
from boligradar.search.evaluate import evaluate
from boligradar.search.fields import FIELDS
from boligradar.search.search import Search, problems


class RatingBody(BaseModel):
    rating: Annotated[int, Field(ge=0, le=2)] | None
    """None takes the rating back."""


def _checked(search: Search) -> Search:
    if found := problems(search, FIELDS):
        raise HTTPException(422, f"This search cannot be used: {'; '.join(found)}.")
    return search


CheckedSearch = Annotated[Search, Depends(_checked)]


def search_routes(
    database: Database, homes: HomeStore, settings: Settings, collector: Collector
) -> APIRouter:
    routes = APIRouter(prefix="/api")
    searches = SearchStore(database)
    ratings = RatingStore(database, settings.people)

    @routes.get("/catalogue")
    def catalogue() -> CatalogueView:
        return CatalogueView.current(settings.loan)

    @routes.get("/searches")
    def list_searches() -> list[SearchView]:
        return [SearchView(id=key, search=search) for key, search in searches.all().items()]

    @routes.post("/searches", status_code=201)
    def add_search(search: CheckedSearch) -> SearchView:
        search_id = searches.add(search)
        collector.collect_new(search.areas)
        return SearchView(id=search_id, search=search)

    @routes.put("/searches/{search_id}", status_code=204)
    def replace_search(search_id: int, search: CheckedSearch) -> None:
        if not searches.replace(search_id, search):
            raise HTTPException(404, "There is no such search.")
        collector.collect_new(search.areas)

    @routes.delete("/searches/{search_id}", status_code=204)
    def delete_search(search_id: int) -> None:
        searches.delete(search_id)

    @routes.post("/evaluate")
    def evaluate_search(
        search: CheckedSearch,
        rows: Annotated[int, Query(ge=0, le=10_000)] = 100,
        hidden: bool = False,
        search_id: int | None = None,
    ) -> EvaluationView:
        """Apply a search that the user may still be editing, without storing it.

        With `hidden`, the answer has the homes that the limits rule out, with the reasons.
        The ratings belong to the stored search `search_id`.
        """
        today = date.today()
        rated = {} if search_id is None else ratings.averages(search_id)
        for_sale = [
            assess(home, search.budget, settings, today, rated.get(home.id))
            for home in homes.all()
            if home.status is Status.FOR_SALE
        ]
        return EvaluationView.of(search, evaluate(search, for_sale, hidden=hidden), rows)

    @routes.get("/searches/{search_id}/homes/{home_id}")
    def get_home(search_id: int, home_id: int) -> HouseView:
        """A home as this search sees it, because the loan depends on the budget."""
        search, home = searches.get(search_id), homes.get(home_id)
        if search is None or home is None:
            raise HTTPException(404, "There is no such home.")
        today = date.today()
        return HouseView.with_costs(
            search,
            assess(home, search.budget, settings, today, ratings.averages(search_id).get(home_id)),
            costs_of(home, search.budget, settings, today),
            ratings.of_home(search_id, home_id),
        )

    @routes.put("/searches/{search_id}/homes/{home_id}/ratings/{person}", status_code=204)
    def rate_home(search_id: int, home_id: int, person: str, body: RatingBody) -> None:
        if searches.get(search_id) is None or homes.get(home_id) is None or person not in settings.people:
            raise HTTPException(404, "There is no such home or person.")
        ratings.rate(search_id, home_id, person, body.rating)

    return routes
