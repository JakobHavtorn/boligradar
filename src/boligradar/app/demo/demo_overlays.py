"""The invented overlays of the demo: risks and nature around the invented homes, and pictures.

Nothing here asks a service. The invented shapes stand near the invented homes, so that the page
and its tests can show the overlays of the map without the internet.
"""

from __future__ import annotations

from io import BytesIO
from typing import Any

from PIL import Image, ImageDraw

from boligradar.registers.base import Unavailable
from boligradar.registers.noise import _COLOURS
from boligradar.registers.overlays import (
    AERIAL,
    AERIAL_OVERLAY,
    FLOODING,
    FLOODING_OVERLAY,
    NATURE,
    NATURE_OVERLAY,
    NOISE,
    NOISE_OVERLAY,
    SOIL,
    SOIL_OVERLAY,
    Overlay,
)


class InventedOverlays:
    """Answers with invented tiles and shapes, in the same words as the real ones."""

    def __init__(self) -> None:
        self._pictures = {NOISE: _invented_noise(), AERIAL: _invented_aerial()}

    def view(self) -> list[Overlay]:
        """The same overlays as the real ones, and the aerial photos, whose invented token works."""
        return [NOISE_OVERLAY, SOIL_OVERLAY, FLOODING_OVERLAY, NATURE_OVERLAY, AERIAL_OVERLAY]

    def tile(self, id: str, zoom: int, x: int, y: int) -> tuple[str, bytes] | Unavailable | None:
        if id not in self._pictures:
            raise KeyError(id)
        return self._pictures[id]

    def shapes(self, id: str, zoom: int, x: int, y: int) -> dict[str, Any] | Unavailable:
        if id == SOIL:
            return _invented_collection(
                {
                    "status": "documented",
                    "number": "101-001",
                    "name": "Invented garage",
                    "report_url": "https://jord.miljoeportal.dk/report/?elav=2000101&matrnr=1a",
                },
                [[10.05, 56.25], [10.35, 56.25], [10.35, 56.05], [10.05, 56.05]],
            )
        if id == FLOODING:
            return _invented_collection(
                {"kind": "hollow", "depth": 1.2, "rain": 45, "area": 3000},
                [[10.22, 56.16], [10.24, 56.155], [10.235, 56.145], [10.215, 56.15]],
            )
        if id == NATURE:
            return _invented_collection(
                {"type": "meadow"},
                [[10.25, 56.17], [10.27, 56.16], [10.265, 56.15], [10.245, 56.16]],
            )
        raise KeyError(id)


def _invented_collection(properties: dict[str, Any], corners: list[list[float]]) -> dict[str, Any]:
    """One area, closed, in the same form as the answer of a register."""
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": properties,
                "geometry": {"type": "Polygon", "coordinates": [[*corners, corners[0]]]},
            }
        ],
    }


def _invented_noise() -> tuple[str, bytes]:
    """Bands in the colours of the steps of the source, so that the legend and the tile agree."""
    steps = sorted((level, colour) for colour, level in _COLOURS.items() if level >= 55)
    picture = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    pen = ImageDraw.Draw(picture)
    for index, (_, colour) in enumerate(steps[:3]):
        pen.rectangle((0, index * 60, 255, index * 60 + 50), fill=(*colour, 179))
    out = BytesIO()
    picture.save(out, format="PNG")
    return "image/png", out.getvalue()


def _invented_aerial() -> tuple[str, bytes]:
    """A field with a road and a house, in the place of the photos of the spring flight."""
    picture = Image.new("RGB", (256, 256), (116, 138, 88))
    pen = ImageDraw.Draw(picture)
    pen.rectangle((0, 150, 255, 170), fill=(150, 150, 150))  # a road
    pen.rectangle((60, 60, 120, 130), fill=(120, 100, 90))  # a house
    pen.rectangle((180, 190, 230, 240), fill=(90, 110, 70))  # a garden with trees
    out = BytesIO()
    picture.save(out, format="JPEG", quality=90)
    return "image/jpeg", out.getvalue()
