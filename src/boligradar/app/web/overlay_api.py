"""The endpoints for the overlays of the map: what there is, and the tiles and shapes of each one.

Each tile and shape comes from here, never from the authority: the server fetched it and keeps a
copy, so the page stays local and an area seen before works offline.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from boligradar.registers.base import Unavailable
from boligradar.registers.overlays import Overlay


class LegendView(BaseModel):
    key: str  # what the page names the mark, so that the text can be in both languages
    colour: str  # as the source draws it, or as the page draws the shapes


class OverlayView(BaseModel):
    id: str
    kind: str  # "tiles": one picture per tile; "shapes": GeoJSON
    credit: str  # shown wherever the data is shown
    date: str | None  # of the data. None: the page says the register is updated all the time
    legend: list[LegendView]
    zoom: int  # the tiles of the shapes, on the grid of the page

    @classmethod
    def of(cls, overlay: Overlay) -> OverlayView:
        return cls(
            id=overlay.id,
            kind=overlay.kind,
            credit=overlay.credit,
            date=overlay.date,
            legend=[LegendView(key=key, colour=colour) for key, colour in overlay.legend],
            zoom=overlay.zoom,
        )


class OverlayService(Protocol):
    """What the overlays answer, also for the invented ones of the demo."""

    def view(self) -> Sequence[Overlay]: ...

    def tile(self, id: str, zoom: int, x: int, y: int) -> tuple[str, bytes] | Unavailable | None: ...

    def shapes(self, id: str, zoom: int, x: int, y: int) -> dict[str, Any] | Unavailable: ...


def overlay_routes(overlays: OverlayService | None) -> APIRouter:
    routes = APIRouter(prefix="/api/overlays")

    @routes.get("")
    def get_overlays() -> list[OverlayView]:
        if overlays is None:
            return []
        return [OverlayView.of(one) for one in overlays.view()]

    @routes.get("/{id}/tiles/{zoom}/{x}/{y}")
    def get_overlay_tile(id: str, zoom: int, x: int, y: int) -> Response:
        """A picture of one tile, drawn from the copy of the pictures of the authority."""
        _check_tile(zoom, x, y)
        try:
            tile = overlays.tile(id, zoom, x, y) if overlays is not None else None
        except KeyError:
            raise HTTPException(404, "There is no such overlay.") from None
        if isinstance(tile, Unavailable):
            raise HTTPException(503, tile.reason)
        if tile is None:  # Nothing of the overlay is mapped on this tile.
            return Response(status_code=204)
        media_type, content = tile
        # The copy on this computer is what the page sees, so it never changes.
        return Response(content, media_type=media_type, headers=_KEPT)

    @routes.get("/{id}/shapes/{zoom}/{x}/{y}")
    def get_overlay_shapes(id: str, zoom: int, x: int, y: int) -> Response:
        """The shapes of one tile, as GeoJSON in longitude and latitude."""
        _check_tile(zoom, x, y)
        try:
            shapes = overlays.shapes(id, zoom, x, y) if overlays is not None else None
        except KeyError:
            raise HTTPException(404, "There is no such overlay.") from None
        if isinstance(shapes, Unavailable):
            raise HTTPException(503, shapes.reason)
        assert shapes is not None
        # A register answers again after a week, so an hour of the browser is honest.
        return JSONResponse(shapes, headers={"Cache-Control": "private, max-age=3600"})

    return routes


def _check_tile(zoom: int, x: int, y: int) -> None:
    if not 0 <= zoom <= 22 or not 0 <= x < 2**zoom or not 0 <= y < 2**zoom:
        raise HTTPException(404, "There is no such tile.")


_KEPT = {"Cache-Control": "private, max-age=31536000, immutable"}
