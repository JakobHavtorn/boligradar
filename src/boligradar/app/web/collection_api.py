"""The endpoints for collecting homes."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from boligradar.app.collecting.collector import Activity, Collector
from boligradar.app.collecting.coverage import RegionCoverage, coverage
from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.run_store import RunResult, RunStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.model import Area, Sentence, SourceWarning, TextKey, sentence


class ActivityView(BaseModel):
    source: str
    area: Area
    found: int
    pages_read: int
    pages: int | None  # None until the list of homes is complete

    @classmethod
    def of(cls, activity: Activity) -> ActivityView:
        return cls(source=activity.source, area=activity.area, **activity.progress._asdict())


class AreaView(BaseModel):
    """How the last run for one area of a search went."""

    source: str
    area: Area
    last_complete: datetime | None
    failed: bool
    warnings: list[SourceWarning]  # the warnings of the last run, by kind and site, when it completed
    # The sentences of a run from before the warnings kept their kind, or the error of a failed run.
    message: list[Sentence]


class CheckingView(BaseModel):
    """How far the questions to the registers about the places of the homes are."""

    done: int
    all: int


class CollectionView(BaseModel):
    is_running: bool
    activity: ActivityView | None
    checking: CheckingView | None  # how far the questions to the registers about the places are
    waiting: int
    problem: Sentence | None
    register_problem: Sentence | None  # why some addresses, borders or places have not been looked up
    sources: list[str]
    areas: list[AreaView]


def _of_result(result: RunResult | None, source: str, area: Area) -> AreaView:
    """How the last run went, with its warnings and its older sentences apart.

    A run from before the warnings kept their kind, site and homes stored finished sentences; the page
    shows those as their own lines, until the next run stores its warnings again.
    """
    if result is None:
        return AreaView(source=source, area=area, last_complete=None, failed=False, warnings=[], message=[])
    return AreaView(
        source=source,
        area=area,
        last_complete=result.last_complete,
        failed=not result.complete,
        warnings=[one for one in result.message if isinstance(one, SourceWarning)],
        message=[one for one in result.message if isinstance(one, Sentence)],
    )


def collection_routes(
    searches: SearchStore, homes: HomeStore, runs: RunStore, collector: Collector
) -> APIRouter:
    routes = APIRouter(prefix="/api")

    @routes.get("/searches/{search_id}/coverage")
    def get_coverage(search_id: int) -> list[RegionCoverage]:
        search = searches.get(search_id)
        if search is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_SEARCH))
        return coverage(search, homes.all(), collector.source_names, runs.results())

    @routes.get("/collection")
    def get_collection() -> CollectionView:
        activity, checking, results = collector.activity, collector.checking, runs.results()
        areas = []
        for area, home_types in searches.wanted().items():
            for source in collector.source_names:
                result = results.get((source, area))
                if result and not home_types <= result.home_types:
                    result = None
                areas.append(_of_result(result, source, area))
        return CollectionView(
            is_running=collector.is_running,
            activity=ActivityView.of(activity) if activity else None,
            checking=CheckingView(**checking._asdict()) if checking else None,
            waiting=collector.waiting,
            problem=collector.problem,
            register_problem=collector.register_problem,
            sources=collector.source_names,
            areas=areas,
        )

    @routes.post("/collection", status_code=202)
    def start_collection() -> CollectionView:
        """Collect the regions of all searches in the background."""
        collector.collect_all(searches.wanted())
        return get_collection()

    @routes.post("/collection/due")
    def collect_due() -> CollectionView:
        """Collect the regions whose last run is old. The page asks this when it opens, or comes back."""
        collector.collect_due(searches.wanted())
        return get_collection()

    return routes
