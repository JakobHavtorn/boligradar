"""The endpoints to read a home with the model."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from boligradar.app.home_store import HomeStore
from boligradar.app.model_desk import ModelOff
from boligradar.app.reading_desk import ReadingDesk
from boligradar.extraction.harness import HarnessError


def reading_routes(homes: HomeStore, desk: ReadingDesk) -> APIRouter:
    routes = APIRouter(prefix="/api/homes/{home_id}/reading")

    @routes.post("", status_code=202)
    def read_home(home_id: int) -> None:
        if homes.get(home_id) is None:
            raise HTTPException(404, "There is no such home.")
        try:
            desk.read(home_id)
        except (ModelOff, HarnessError) as error:
            raise HTTPException(409, str(error)) from error

    @routes.delete("", status_code=204)
    def stop_reading(home_id: int) -> None:
        desk.stop(home_id)

    return routes
