"""The endpoints for collecting homes."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel

from boligradar.app.collector import Activity, Collector
from boligradar.app.database import Database
from boligradar.app.run_store import RunStore
from boligradar.app.search_store import SearchStore
from boligradar.model import Area


class ActivityView(BaseModel):
    source: str
    area: Area
    found: int
    pages_read: int
    pages: int | None
    """None until the list of homes is complete."""

    @classmethod
    def of(cls, activity: Activity) -> ActivityView:
        return cls(source=activity.source, area=activity.area, **activity.progress._asdict())


class AreaView(BaseModel):
    """How the last run for one area of a search went."""

    source: str
    area: Area
    last_complete: datetime | None
    failed: bool
    message: str | None


class CollectionView(BaseModel):
    is_running: bool
    activity: ActivityView | None
    waiting: int
    problem: str | None
    sources: list[str]
    areas: list[AreaView]


def collection_routes(database: Database, collector: Collector) -> APIRouter:
    routes = APIRouter(prefix="/api/collection")
    searches, runs = SearchStore(database), RunStore(database)

    @routes.get("")
    def get_collection() -> CollectionView:
        activity, results = collector.activity, runs.results()
        areas = []
        for area in searches.areas():
            for source in collector.source_names:
                result = results.get((source, area))
                areas.append(
                    AreaView(
                        source=source,
                        area=area,
                        last_complete=result.last_complete if result else None,
                        failed=result is not None and not result.complete,
                        message=result.message if result else None,
                    )
                )
        return CollectionView(
            is_running=collector.is_running,
            activity=ActivityView.of(activity) if activity else None,
            waiting=collector.waiting,
            problem=collector.problem,
            sources=collector.source_names,
            areas=areas,
        )

    @routes.post("", status_code=202)
    def start_collection() -> CollectionView:
        """Collect the regions of all searches in the background."""
        collector.collect_all(searches.areas())
        return get_collection()

    return routes
