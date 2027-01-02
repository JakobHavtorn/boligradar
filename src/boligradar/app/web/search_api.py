"""The endpoints for searches."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import Field

from boligradar.app.collecting.collector import Collector
from boligradar.app.home_page.views import (
    CatalogueView,
    EvaluationView,
    GroupingView,
    SearchView,
    having_news,
)
from boligradar.app.judging.assess import Assessor
from boligradar.app.judging.news import NewsDesk
from boligradar.app.judging.travel_desk import TravelDesk
from boligradar.app.reading.measure_desk import MeasureDesk
from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.app.storage.settings import Settings
from boligradar.app.storage.tag_store import TagStore
from boligradar.model import Status, TextKey, sentence
from boligradar.search.evaluate import evaluate
from boligradar.search.fields import Field as SearchField
from boligradar.search.groups import group_homes, problem_with
from boligradar.search.search import Search, problems


class Show(StrEnum):
    """Which homes of a search the page asks for."""

    MATCHES = "matches"
    NEWS = "news"  # only the homes that changed since the last visit
    HIDDEN = "hidden"  # the homes that the limits rule out, with the reasons


def search_routes(
    searches: SearchStore,
    homes: HomeStore,
    settings: Settings,
    assessor: Assessor,
    news: NewsDesk,
    collector: Collector,
    travel: TravelDesk,
    questions: OwnQuestionStore,
    measuring: MeasureDesk,
    tags: TagStore,
) -> APIRouter:
    routes = APIRouter(prefix="/api")

    def check(search: Search) -> Mapping[str, SearchField]:
        """The fields that the search can use now."""
        fields = questions.fields()
        if found := problems(search, fields, settings.people):
            raise HTTPException(422, sentence(TextKey.ERROR_SEARCH_CANNOT_BE_USED, "; ".join(found)))
        return fields

    def marks() -> dict[int, tuple[str, ...]]:
        """The name of each tag of each home, so that the search can sort and group by them."""
        names = {tag.id: tag.name for tag in tags.all()}
        return {home: tuple(names[one] for one in own) for home, own in tags.of_homes().items()}

    def collect_new(search: Search) -> None:
        """Another search can need more home types in the same areas, and one run collects them all."""
        wanted = searches.wanted()
        collector.collect_new({area: wanted[area] for area in search.areas})

    @routes.get("/catalogue")
    def catalogue() -> CatalogueView:
        return CatalogueView.current(
            questions.fields(), settings.loan, settings.people, measuring.of_reading()
        )

    @routes.get("/searches")
    def list_searches() -> list[SearchView]:
        return [SearchView(id=key, search=search) for key, search in searches.all().items()]

    @routes.post("/searches", status_code=201)
    def add_search(search: Search) -> SearchView:
        check(search)
        search_id = searches.add(search)
        news.mark_seen(search_id, search)
        collect_new(search)
        return SearchView(id=search_id, search=search)

    @routes.put("/searches/{search_id}", status_code=204)
    def replace_search(search_id: int, search: Search) -> None:
        check(search)
        if not searches.replace(search_id, search):
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_SEARCH))
        news.follow(search_id, search)
        collect_new(search)

    @routes.delete("/searches/{search_id}", status_code=204)
    def delete_search(search_id: int) -> None:
        searches.delete(search_id)

    @routes.post("/searches/{search_id}/seen", status_code=204)
    def mark_seen(search_id: int) -> None:
        search = searches.get(search_id)
        if search is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_SEARCH))
        news.mark_seen(search_id, search)

    @routes.post("/evaluate")
    def evaluate_search(
        search: Search,
        rows: Annotated[int, Query(ge=0, le=10_000)] = 100,
        show: Show = Show.MATCHES,
        search_id: int | None = None,
        homes_only: Annotated[list[int], Query()] = [],  # noqa: B006
        tag: int | None = None,
    ) -> EvaluationView:
        """Apply a search that the user may still be editing, without storing it.

        The assessments and the news belong to the stored search `search_id`. With `homes_only`, the
        other matches stay out of the answer, and the limits still count. With `tag`, the answer holds
        only the homes with that tag, however the search judges them, because the user chose them.
        """
        fields = check(search)
        answered = travel.answered
        found = {} if search_id is None else news.of(search_id)
        own = marks()
        if tag is not None:
            chosen = tags.homes_of(tag)
            if chosen is None:
                raise HTTPException(404, "There is no such tag.")
            marked = [one for one in (homes.get(home) for home in chosen) if one is not None]
            evaluation = assessor.evaluate(marked, search, search_id, fields, keep_all=True, marks=own)
            return EvaluationView.of(
                search, evaluation, [], found, rows, travel.progress_since(answered), only_news=False
            )
        for_sale, gone = [], []
        for home in homes.all():
            if home.status is Status.FOR_SALE:
                for_sale.append(home)
            elif home.id in found:
                gone.append(home)
        evaluation = assessor.evaluate(
            for_sale, search, search_id, fields, hidden=show is Show.HIDDEN, marks=own
        )
        gone_matches = assessor.evaluate(gone, search, search_id, fields, marks=own).matches
        return EvaluationView.of(
            search,
            evaluation,
            gone_matches,
            found,
            rows,
            travel.progress_since(answered),
            only_news=show is Show.NEWS,
            homes_only=homes_only,
        )

    @routes.post("/groups")
    def group_search(
        search: Search,
        by: str,
        borders: Annotated[list[Annotated[Decimal, Field(allow_inf_nan=False)]], Query()] = [],  # noqa: B006
        rows: Annotated[int, Query(ge=0, le=10_000)] = 3,
        only: str | None = None,
        show: Show = Show.MATCHES,
        search_id: int | None = None,
    ) -> GroupingView:
        """The homes of a search in groups: by region, or by the values of a field.

        A number has groups between `borders`, and round borders of our own when there are none.
        """
        fields = check(search)
        if problem := problem_with(by, borders, fields):
            raise HTTPException(422, sentence(TextKey.ERROR_CANNOT_GROUP, problem))
        answered = travel.answered
        found = {} if search_id is None else news.of(search_id)
        for_sale = [home for home in homes.all() if home.status is Status.FOR_SALE]
        subjects = assessor.assess(for_sale, search, search_id, fields)
        matches = evaluate(search, subjects, fields, show is Show.HIDDEN, marks=marks()).matches
        if show is Show.NEWS:
            matches = having_news(matches, found)
        groups = group_homes(search, subjects, matches, by, borders, fields, marks())
        return GroupingView.of(search, groups, found, rows, only, travel.progress_since(answered))

    return routes
