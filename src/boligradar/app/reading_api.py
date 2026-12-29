"""The endpoints to read a home with the model."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from boligradar.app.correction_store import CorrectionStore
from boligradar.app.home_store import HomeStore, now
from boligradar.app.model_desk import ModelOff
from boligradar.app.reading_desk import ReadingDesk
from boligradar.extraction.harness import HarnessError
from boligradar.facts import FACTS, fits
from boligradar.model import FactValue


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


class CorrectionBody(BaseModel):
    value: FactValue | None  # None rejects what the model read


def fact_routes(homes: HomeStore, corrections: CorrectionStore) -> APIRouter:
    """What the user says about the facts that a model read."""
    routes = APIRouter(prefix="/api/homes/{home_id}/facts/{key}")

    @routes.put("", status_code=204)
    def correct(home_id: int, key: str, body: CorrectionBody) -> None:
        if homes.get(home_id) is None or key not in FACTS:
            raise HTTPException(404, "There is no such home, or no such fact.")
        if body.value is not None and not fits(FACTS[key], body.value):
            raise HTTPException(422, f"{FACTS[key].label} cannot have this value.")
        corrections.correct(home_id, key, body.value, now())

    @routes.delete("", status_code=204)
    def take_back(home_id: int, key: str) -> None:
        corrections.take_back(home_id, key)

    return routes
