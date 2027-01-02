"""The endpoint that turns a drawing on the map into a region."""

from __future__ import annotations

from typing import Protocol

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from boligradar.app.collecting.collector import Collector
from boligradar.app.storage.home_store import HomeStore
from boligradar.model import (
    DEFAULT_HOME_TYPES,
    Area,
    AreaKind,
    Point,
    Polygon,
    Status,
    TextKey,
    sentence,
    unkeyed,
)
from boligradar.registers.base import NotFound, PublicRegister, Unavailable
from boligradar.search.drawing import DrawingError, repair
from boligradar.search.search import HomeTypes, Region


class Postcodes(PublicRegister[Polygon, tuple[str, ...]], Protocol):
    """Finds the postcodes that a shape touches."""

    @property
    def problem(self) -> str | None: ...


class DrawingBody(BaseModel):
    points: list[Point]
    home_types: HomeTypes = DEFAULT_HOME_TYPES  # those of the search that gets the region


class DrawingView(BaseModel):
    """What a drawing would mean as a region. Nothing is stored or collected yet."""

    drawing: list[Point]  # repaired
    postcodes: list[str]  # all that it touches
    new_postcodes: list[str]  # those that we have to collect first
    homes: int  # collected homes of these types for sale inside the drawing
    unplaced: int  # collected homes in its postcodes whose place we do not know


def drawing_routes(postcodes: Postcodes, homes: HomeStore, collector: Collector) -> APIRouter:
    routes = APIRouter(prefix="/api/drawings")

    @routes.get("")
    def can_draw() -> dict[str, str | None]:
        """Why the user cannot draw now, if so."""
        return {"problem": postcodes.problem}

    @routes.post("")
    def check_drawing(body: DrawingBody) -> DrawingView:
        try:
            shape = repair(body.points)
        except DrawingError as error:
            raise HTTPException(422, unkeyed(str(error))) from error
        [answer] = postcodes.lookup([((*shape, shape[0]),)])
        if isinstance(answer, Unavailable):
            raise HTTPException(503, unkeyed(answer.reason))
        if isinstance(answer, NotFound):
            raise HTTPException(422, sentence(TextKey.ERROR_TOUCHES_NO_POSTCODE))
        region = Region(name="", postcodes=answer.value, drawing=shape)
        areas = [Area(kind=AreaKind.POSTCODE, code=code) for code in answer.value]
        placed = [
            region.contains(home)
            for home in homes.all()
            if home.status is Status.FOR_SALE and home.home_type in body.home_types
        ]
        return DrawingView(
            drawing=list(shape),
            postcodes=list(answer.value),
            new_postcodes=[area.code for area in collector.untried(dict.fromkeys(areas, body.home_types))],
            homes=placed.count(True),
            unplaced=placed.count(None),
        )

    return routes
