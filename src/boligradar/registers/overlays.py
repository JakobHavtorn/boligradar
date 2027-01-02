"""The overlays of the map: risks and nature as shapes, and pictures for noise and aerial photos.

The page is local: the server fetches each tile or shape, keeps a copy, and the page gets it from
/api/... . An area seen before works offline. The rules for collecting are written for the sites of
agents; the open services of the authorities are fetched together, as the map needs them, when the
user switches an overlay on.

Each overlay reuses the layers and the terms of a register module, so there is no second list:
noise the pictures of `noise.py`, soil the two layers of `soil.py`, flooding the two layers of
`water.py`, nature the two layers of `nature.py`, and aerial photos the service of
`dataforsyningen.py`.

The picture overlays arrive in EPSG:25832 on the tile grid of the Danish map services, which the
page cannot draw. So this puts them on the Web Mercator grid of the page: for each tile it fetches
the covering pictures of the source, and draws them again into the tile of the page. The grid of
the map services has 256-pixel tiles with the origin (120000, 6500000) and a resolution that
doubles with each level, from 1638.4 metres per pixel at L00 up to L15. Read from the capabilities
of MiljøGIS, and from the documentation of Dataforsyningen, on 2 January 2027.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import timedelta
from io import BytesIO
from math import atan, degrees, exp, floor, pi
from pathlib import Path
from typing import Any, NamedTuple

from PIL import Image

from boligradar.model import NatureType, SoilStatus
from boligradar.registers.base import UNEXPECTED_FORM, Unavailable
from boligradar.registers.coordinates import to_degrees, to_metres
from boligradar.registers.courier import Courier
from boligradar.registers.datafordeler import KeyState
from boligradar.registers.dataforsyningen import Dataforsyningen
from boligradar.registers.map_service import Box, Layer, MapService
from boligradar.registers.nature import _AREAS, _IN_FORCE, _NATURE, _STREAMS, _TYPES
from boligradar.registers.noise import (
    _AIRPORT_BY_DAY,
    _COLOURS,
    _NORTH,
    _PIXELS,
    _RAILWAYS,
    _ROADS,
    _TILES,
    _VISIBLE,
    _WEST,
    _by_day,
)
from boligradar.registers.plans import PLANDATA
from boligradar.registers.soil import _LAYERS, _SOIL, _parcels_of, _report
from boligradar.registers.water import _HOLLOWS, _MARKED, _THREATS, MILJOEGIS, WaterRegister

PICTURES = "tiles"  # what the page asks as one picture per tile
SHAPES = "shapes"  # what the page asks as GeoJSON
NOISE, SOIL, FLOODING, NATURE, AERIAL = "noise", "soil", "flooding", "nature", "aerial"

# The layers of the noise map of 2022, by day. The register reads the same layers for one home.
_NOISE_LAYERS = (*_by_day(_ROADS), *_by_day(_RAILWAYS), _AIRPORT_BY_DAY)

_BASE_RESOLUTION = 1638.4  # metres per pixel at L00
_FINEST_NOISE = 10  # The pictures of level 10 have 1.6 metres per pixel; closer ones are slow.
_FINEST_AERIAL = 15
# The Web Mercator grid of the page, whose tiles have 256 pixels too.
_MERCATOR_RADIUS = 6378137.0  # metres
_MERCATOR_SIZE = pi * _MERCATOR_RADIUS  # half of the world, top to bottom and left to right

_QUADS = 16  # per side of the tile, so the drawing bends at most every 16 pixels

_SHAPES_ZOOM = 13  # the tiles that the page asks about: about 2.7 km, where the map shows streets
_SHAPES_FRESH_FOR = timedelta(days=7)  # then the register is asked again; the copy stays for offline
_MOST_TILE_ASKS = 16  # when a register cannot answer for one box, this many smaller boxes still may


class Overlay(NamedTuple):
    """One overlay of the map, as the page needs to describe it."""

    id: str
    kind: str  # `PICTURES` or `SHAPES`
    credit: str  # shown wherever the data is shown
    date: str | None  # of the data. None: the page says the register is updated all the time
    legend: tuple[tuple[str, str], ...]  # how the page names each mark, and its colour
    zoom: int  # the tiles of the shapes, on the grid of the page. 0 for pictures


def _hex(colour: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*colour)


# The steps of the map of the day, in the colours of its source. The step of 50 dB is only at night.
_NOISE_LEGEND = tuple(
    (str(level), _hex(colour))
    for colour, level in sorted(_COLOURS.items(), key=lambda one: one[1])
    if level >= 55
)

NOISE_OVERLAY = Overlay(
    id=NOISE,
    kind=PICTURES,
    credit="Støj: Støjkortlægning 2022, Miljøstyrelsen",
    date="2022",
    legend=_NOISE_LEGEND,
    zoom=0,
)
SOIL_OVERLAY = Overlay(
    id=SOIL,
    kind=SHAPES,
    # The credit of `SoilRegister` names Danmarks Arealinformation too, whose classified areas
    # are not a part of this overlay.
    credit="Jordforurening: DKJord, Danmarks Miljøportal",
    date=None,
    legend=((SoilStatus.SUSPECTED.value, "#e0a020"), (SoilStatus.DOCUMENTED.value, "#d03030")),
    zoom=_SHAPES_ZOOM,
)
FLOODING_OVERLAY = Overlay(
    id=FLOODING,
    kind=SHAPES,
    credit=WaterRegister.credit,
    date=None,
    legend=(("hollow", "#4090d0"), ("flood", "#20a0a0"), ("erosion", "#b060c0")),
    zoom=_SHAPES_ZOOM,
)
NATURE_OVERLAY = Overlay(
    id=NATURE,
    kind=SHAPES,
    credit="Beskyttet natur: Danmarks Arealinformation, Danmarks Miljøportal",
    date=None,
    # The water types are blue, the open types green, and the rest earthy.
    legend=(
        ("lake", "#4070d0"),
        ("bog", "#50a060"),
        ("meadow", "#60b060"),
        ("salt_meadow", "#70c0c0"),
        ("heath", "#a08050"),
        ("grassland", "#b0a060"),
        ("unknown", "#808080"),
        ("stream", "#4090d0"),
    ),
    zoom=_SHAPES_ZOOM,
)
AERIAL_OVERLAY = Overlay(
    id=AERIAL,
    kind=PICTURES,
    credit="Aerial photos: Forårsbilleder ortofoto, GeoDanmark, Klimadatastyrelsen, CC BY 4.0",
    date="2026",  # the year that the photos were taken
    legend=(),
    zoom=0,
)
_OVERLAYS = (NOISE_OVERLAY, SOIL_OVERLAY, FLOODING_OVERLAY, NATURE_OVERLAY)


class Overlays:
    """Serves the overlays from a copy that stays on this computer.

    The requests of the page arrive together, and several tiles can need the same picture of the
    source. One lock per cached piece makes sure that each piece is fetched once.
    """

    def __init__(
        self,
        folder: Path,
        aerial: Dataforsyningen | None = None,
        *,
        noise: Courier | None = None,
        soil: MapService | None = None,
        klima: MapService | None = None,
        plans: MapService | None = None,
        areas: MapService | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._folder = folder
        self._aerial = aerial
        self._noise = noise or Courier("The noise map", _TILES)
        self._soil = soil or MapService("DKJord", _SOIL)
        self._klima = klima or MapService("MiljøGIS", MILJOEGIS)
        self._plans = plans or MapService("Plandata.dk", PLANDATA)
        self._areas = areas or MapService("Danmarks Arealinformation", _AREAS)
        self._clock = clock
        self._locks = _Locks()

    def view(self) -> list[Overlay]:
        """The overlays that the page can switch on. Aerial photos only while their token works."""
        found = list(_OVERLAYS)
        if self._aerial and self._aerial.key_state() is KeyState.WORKS:
            found.append(AERIAL_OVERLAY)
        return found

    def tile(self, id: str, zoom: int, x: int, y: int) -> tuple[str, bytes] | Unavailable | None:
        """One tile of a picture overlay, on the grid of the page. None: nothing is mapped here."""
        if id not in (NOISE, AERIAL):
            raise KeyError(id)
        if id == NOISE:
            return self._tile_of_pictures(
                zoom,
                x,
                y,
                NOISE,
                _level_of(zoom, _FINEST_NOISE),
                self._noise_picture,
                Image.Resampling.NEAREST,
                None,
            )
        if id == AERIAL:
            if self._aerial is None:
                return None
            return self._tile_of_pictures(
                zoom,
                x,
                y,
                AERIAL,
                _level_of(zoom, _FINEST_AERIAL),
                self._aerial_picture,
                Image.Resampling.BILINEAR,
                (255, 255, 255, 0),
            )
        raise KeyError(id)

    def shapes(self, id: str, zoom: int, x: int, y: int) -> dict[str, Any] | Unavailable:
        """One tile of a shape overlay, as GeoJSON in longitude and latitude.

        The answer can hold no features: an area can hold none of what the register maps, which
        says nothing about the risk. `zoom` must be the zoom of the overlay, so that one area
        always has the same answer.
        """
        if id not in (SOIL, FLOODING, NATURE):
            raise KeyError(id)
        if zoom != _SHAPES_ZOOM:
            return Unavailable("This overlay is asked about another zoom.")
        try:
            return self._shapes(id, _box_of(zoom, x, y), x, y)
        except UNEXPECTED_FORM:
            # A part of the answer that we cannot read never means that there is nothing.
            return Unavailable(f"The {id} overlay gave an answer that we cannot read.")

    def _shapes(self, id: str, box: Box, x: int, y: int) -> dict[str, Any] | Unavailable:
        if id == SOIL:
            layers = [(layer, status.value) for status, layer in _LAYERS.items()]
            return self._features(self._soil, layers, box, x, y, _soil_properties)
        if id == FLOODING:
            found: list[dict[str, Any] | None] = []
            for service, layer, mark in (
                (self._klima, _HOLLOWS, _hollow_properties),
                (self._plans, _MARKED, _marked_properties),
            ):
                more = self._kept_shapes(service, layer, box, x, y)
                if isinstance(more, Unavailable):
                    return more
                found += [_feature(mark(one["properties"]), one) for one in more]
            return _collection(found, box)
        areas = self._kept_shapes(self._areas, _NATURE, box, x, y)
        if isinstance(areas, Unavailable):
            return areas
        streams = self._kept_shapes(self._areas, _STREAMS, box, x, y)
        if isinstance(streams, Unavailable):
            return streams
        found = [_nature_feature(one) for one in areas]
        found += [_nature_feature(one) for one in streams]
        return _collection(found, box)

    def _features(
        self,
        service: MapService,
        layers: list[tuple[Layer, str]],
        box: Box,
        x: int,
        y: int,
        properties: Callable[[dict[str, Any], str], dict[str, Any]],
    ) -> dict[str, Any] | Unavailable:
        found: list[dict[str, Any] | None] = []
        for layer, mark in layers:
            more = self._kept_shapes(service, layer, box, x, y)
            if isinstance(more, Unavailable):
                return more
            found += [_feature(properties(one["properties"], mark), one) for one in more]
        return _collection(found, box)

    def _kept_shapes(
        self, service: MapService, layer: Layer, box: Box, x: int, y: int
    ) -> list[dict[str, Any]] | Unavailable:
        """The features of a layer that share a point with the box, from a copy while it is fresh.

        A copy stays when the register does not answer, so an area seen before works offline.
        """
        name = self._folder / "shapes" / f"{_file_name(layer.name)}_{_SHAPES_ZOOM}_{x}_{y}.json"
        with self._locks.at(name):
            old = _read_json(name)
            if old is not None and self._clock() - name.stat().st_mtime < _SHAPES_FRESH_FOR.total_seconds():
                return old
            found = _ask_in_box(service, layer, box, _MOST_TILE_ASKS)
            if isinstance(found, Unavailable):
                return old if old is not None else found
            _write(name, json.dumps(found).encode("utf-8"))
            return found

    def _tile_of_pictures(
        self,
        zoom: int,
        x: int,
        y: int,
        id: str,
        level: int,
        picture: Callable[[int, int, int], bytes | Unavailable | None],
        resampling: Image.Resampling,
        fill: tuple[int, int, int, int] | None,
    ) -> tuple[str, bytes] | Unavailable | None:
        """Draws the tile of the page out of the covering pictures of the source.

        Places that lie outside the tile grid of the map services are left out, and the drawing
        shows nothing there.
        """
        grid = _grid_of(zoom, x, y, level)
        if grid is None:
            return None
        columns, rows, quads = grid
        canvas = Image.new("RGBA", (_PIXELS * len(columns), _PIXELS * len(rows)), (0, 0, 0, 0))
        for north, row in enumerate(rows):
            for east, column in enumerate(columns):
                content = self._kept_picture(id, picture, level, row, column)
                if content is None:
                    continue  # Nothing is mapped here, so the canvas keeps its empty place.
                if isinstance(content, Unavailable):
                    return content
                try:
                    one = Image.open(BytesIO(content)).convert("RGBA")
                except (OSError, SyntaxError, ValueError):
                    return Unavailable(f"The {id} overlay gave a picture that we cannot read.")
                canvas.paste(one, (_PIXELS * east, _PIXELS * north))
        drawn = canvas.transform(
            (_PIXELS, _PIXELS), Image.Transform.MESH, quads, resample=resampling, fillcolor=fill
        )
        out = BytesIO()
        if id == NOISE:
            drawn.save(out, format="PNG")
            return "image/png", out.getvalue()
        drawn.convert("RGB").save(out, format="JPEG", quality=80)
        return "image/jpeg", out.getvalue()

    def _kept_picture(
        self,
        id: str,
        picture: Callable[[int, int, int], bytes | Unavailable | None],
        level: int,
        row: int,
        column: int,
    ) -> bytes | Unavailable | None:
        """The picture of one piece of the source, from the copy on this computer when it is there."""
        name = self._folder / "tiles" / id / f"{level}_{row}_{column}"
        with self._locks.at(name):
            try:
                return name.read_bytes()
            except FileNotFoundError:
                pass
            content = picture(level, row, column)
            if isinstance(content, bytes):
                _write(name, content)
            return content

    def _noise_picture(self, level: int, row: int, column: int) -> bytes | Unavailable | None:
        """All the layers of the noise map of one piece, in one picture.

        Where layers lie over each other, the later one draws on top; each pixel still shows a true
        step of a true source, and the register names the loudest source for a home. The rim of an
        area fades out in the source, and the register reads a pixel only when it is visible, so
        the picture keeps each step with its colour and a hard edge, and the page decides how much
        shows through.
        """
        whole = Image.new("RGBA", (_PIXELS, _PIXELS), (0, 0, 0, 0))
        for layer in _NOISE_LAYERS:
            reply = self._noise.ask(
                {
                    "service": "WMTS",
                    "version": "1.0.0",
                    "request": "GetTile",
                    "layer": f"theme-{layer}",
                    "style": "",
                    "tilematrixset": "EPSG:25832",
                    "tilematrix": f"L{level:02}",
                    "tilerow": str(row),
                    "tilecol": str(column),
                    "format": "image/png",
                }
            )
            if isinstance(reply, Unavailable):
                return reply  # A missing layer would look like "no noise here", which is not true.
            try:
                one = Image.open(BytesIO(reply.content), formats=["PNG"]).convert("RGBA")
            except (OSError, SyntaxError, ValueError):
                return self._noise.unreadable
            if one.size != (_PIXELS, _PIXELS):
                return self._noise.unreadable
            one.putalpha(one.getchannel("A").point(lambda alpha: 255 if alpha >= _VISIBLE else 0))
            whole.paste(one, (0, 0), one)
        out = BytesIO()
        whole.save(out, format="PNG")
        return out.getvalue()

    def _aerial_picture(self, level: int, row: int, column: int) -> bytes | Unavailable | None:
        if self._aerial is None:
            return None
        reply = self._aerial.tile(level, row, column)
        # The service sends white pictures where nothing is photographed, so no answer is no picture.
        return (
            reply.content
            if reply is not None
            else Unavailable("Dataforsyningen did not give this aerial photo.")
        )


def _ask_in_box(service: MapService, layer: Layer, box: Box, asks: int) -> list[dict[str, Any]] | Unavailable:
    """Asks about a box. When the register cannot answer for so many objects, smaller boxes may."""
    features = service.in_box(layer, box)
    if not isinstance(features, Unavailable) or "too many" not in features.reason or asks < 4:
        return features
    half_east, half_north = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    found: list[dict[str, Any]] = []
    for part in (
        (box[0], box[1], half_east, half_north),
        (half_east, box[1], box[2], half_north),
        (box[0], half_north, half_east, box[3]),
        (half_east, half_north, box[2], box[3]),
    ):
        more = _ask_in_box(service, layer, part, asks // 4)
        if isinstance(more, Unavailable):
            return more
        found += more
    return found


def _soil_properties(entry: dict[str, Any], status: str) -> dict[str, Any]:
    """What the page needs about one registered area, with the report of its first parcel."""
    parcels = sorted(_parcels_of(entry))
    return {
        "status": status,
        "number": entry["Lokalitetsnr"],
        "name": " ".join((entry["Lokalitetsnavn"] or "").split()),
        "report_url": _report(parcels[0]) if parcels else None,
    }


def _hollow_properties(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "kind": "hollow",
        "depth": entry["maxdybde_m"],
        "rain": entry["opfyld_mm"],
        "area": entry["areal_m2"],
    }


def _marked_properties(entry: dict[str, Any]) -> dict[str, Any] | None:
    """The threat that the municipality has marked the place for. None: a mark that we do not know."""
    threat = _THREATS.get(entry["omraadekode"])
    return {"kind": threat.value} if threat else None


def _nature_feature(entry: dict[str, Any]) -> dict[str, Any] | None:
    """Only what holds in force; a proposal is not protection yet. None: the page leaves it out."""
    about = entry["properties"]
    if about["Statuskode"] != _IN_FORCE:
        return None
    if about.get("Natyp_kode") is None:  # the layer of streams
        return _feature({"type": "stream"}, entry)
    return _feature({"type": _TYPES.get(about["Natyp_kode"], NatureType.UNKNOWN).value}, entry)


def _feature(properties: dict[str, Any] | None, feature: dict[str, Any]) -> dict[str, Any] | None:
    if properties is None:
        return None
    return {
        "type": "Feature",
        "properties": properties,
        "geometry": _to_degrees(feature["geometry"]),
    }


def _collection(features: list[dict[str, Any] | None], box: Box) -> dict[str, Any]:
    """What the page draws, without the features that say nothing. Empty never means "no risk"."""
    return {
        "type": "FeatureCollection",
        "features": [one for one in features if one],
        "bbox": [box[0], box[1], box[2], box[3]],
    }


def _to_degrees(geometry: dict[str, Any]) -> dict[str, Any]:
    """A geometry of the registers, in longitude and latitude for the page."""
    return geometry | {"coordinates": _positions(geometry["coordinates"], geometry["type"])}


def _positions(coordinates: Any, kind: str) -> Any:
    if kind == "Point":
        east, north = coordinates
        return list(to_degrees(east, north))
    if kind in ("LineString", "MultiPoint"):
        return [list(to_degrees(east, north)) for east, north in coordinates]
    if kind in ("Polygon", "MultiLineString"):
        return [[list(to_degrees(east, north)) for east, north in ring] for ring in coordinates]
    return [[[list(to_degrees(east, north)) for east, north in ring] for ring in one] for one in coordinates]


class _Locks:
    """One lock per name, so that two requests that need the same piece wait for one fetch."""

    def __init__(self) -> None:
        self._all: dict[Path, threading.Lock] = {}
        self._guard = threading.Lock()

    @contextmanager
    def at(self, name: Path) -> Iterator[None]:
        with self._guard:
            lock = self._all.setdefault(name, threading.Lock())
        with lock:
            yield


def _level_of(zoom: int, finest: int) -> int:
    """The level of the source that is at most about twice as fine as the tile of the page."""
    return min(max(zoom - 5, 0), finest)


def _grid_of(zoom: int, x: int, y: int, level: int) -> tuple[list[int], list[int], list[Any]] | None:
    """The pieces of the source that the tile of the page needs, and where each piece of the tile
    comes from. None: the tile holds none of the tile grid of the map services."""
    places = _places_of(zoom, x, y, level)
    easts = [one[0] for row in places for one in row]
    norths = [one[1] for row in places for one in row]
    columns = _in_range(floor(min(easts) / _PIXELS), floor(max(easts) / _PIXELS), level)
    rows = _in_range(floor(min(norths) / _PIXELS), floor(max(norths) / _PIXELS), level)
    if not columns or not rows:
        return None
    first_column, first_row = columns[0], rows[0]
    part = _PIXELS // _QUADS
    quads = []
    for down in range(_QUADS):
        for along in range(_QUADS):
            # The four corners of the piece, in pixels of the source, in the order that Pillow asks.
            quad = tuple(
                value - (first_column * _PIXELS if is_east else first_row * _PIXELS)
                for corner in (
                    places[down][along],
                    places[down][along + 1],
                    places[down + 1][along + 1],
                    places[down + 1][along],
                )
                for is_east, value in ((True, corner[0]), (False, corner[1]))
            )
            quads.append(((along * part, down * part, (along + 1) * part, (down + 1) * part), quad))
    return columns, rows, quads


def _in_range(first: int, last: int, level: int) -> list[int]:
    """The numbers of the pieces of the source that exist, from the numbers that the tile touches."""
    size = 2 ** (level + 1)  # The grid of the map services has two pieces at L00, and doubles.
    return [one for one in range(first, last + 1) if 0 <= one < size]


def _places_of(zoom: int, x: int, y: int, level: int) -> list[list[tuple[float, float]]]:
    """A grid of 17 x 17 points over the tile of the page, in pixels of the source."""
    resolution = _BASE_RESOLUTION / 2**level
    return [
        [_place_of(longitude, latitude, resolution) for longitude, latitude in row]
        for row in _points_of(zoom, x, y)
    ]


def _place_of(longitude: float, latitude: float, resolution: float) -> tuple[float, float]:
    east, north = to_metres(longitude, latitude)
    return (east - _WEST) / resolution, (_NORTH - north) / resolution


def _points_of(zoom: int, x: int, y: int) -> list[list[tuple[float, float]]]:
    """A grid of 17 x 17 points over the tile of the page, in longitude and latitude."""
    size = 2**zoom
    grid = []
    for down in range(_QUADS + 1):
        from_top = _MERCATOR_SIZE * (1 - 2 * (y + down / _QUADS) / size)
        latitude = degrees(2 * atan(exp(from_top / _MERCATOR_RADIUS)) - pi / 2)
        grid.append([((x + along / _QUADS) / size * 360 - 180, latitude) for along in range(_QUADS + 1)])
    return grid


def _box_of(zoom: int, x: int, y: int) -> Box:
    """The tile of the page, as a box in metres of the registers."""
    metres = [to_metres(longitude, latitude) for row in _points_of(zoom, x, y) for longitude, latitude in row]
    easts = [one[0] for one in metres]
    norths = [one[1] for one in metres]
    return min(easts), min(norths), max(easts), max(norths)


def _file_name(name: str) -> str:
    """The name of a layer, without the colon that a file name cannot hold."""
    return name.replace(":", "_")


def _write(name: Path, content: bytes) -> None:
    """Keeps what a service answered, whole, or not at all."""
    name.parent.mkdir(parents=True, exist_ok=True)
    half = name.parent / (name.name + ".half")
    half.write_bytes(content)
    half.replace(name)


def _read_json(name: Path) -> list[dict[str, Any]] | None:
    try:
        answer = json.loads(name.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None
    return answer if isinstance(answer, list) else None
