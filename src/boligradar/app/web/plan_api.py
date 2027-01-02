"""The endpoints for the fetching of local plans."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from boligradar.app.reading.plan_fetcher import PlanFetcher
from boligradar.model import Sentence, unkeyed


class FailedView(BaseModel):
    url: str
    problem: Sentence


class LocalPlansView(BaseModel):
    is_on: bool  # in the settings
    waiting: int  # plans that we have not asked for yet
    is_fetching: bool
    is_stopped: bool
    problem: Sentence | None
    fetched: int
    without_text: int  # of the fetched ones, those that are only pictures
    failed: list[FailedView]


def local_plan_routes(fetcher: PlanFetcher) -> APIRouter:
    routes = APIRouter(prefix="/api/local-plans")

    @routes.get("")
    def get_state() -> LocalPlansView:
        state = fetcher.progress()
        failed = [FailedView(url=one.url, problem=unkeyed(one.problem)) for one in state.failed]
        return LocalPlansView(is_on=fetcher.is_on, **state._asdict() | {"failed": failed})

    @routes.post("", status_code=202)
    def resume() -> LocalPlansView:
        """Continue, and try again what failed."""
        fetcher.resume()
        return get_state()

    @routes.delete("")
    def stop() -> LocalPlansView:
        fetcher.stop()
        return get_state()

    return routes
