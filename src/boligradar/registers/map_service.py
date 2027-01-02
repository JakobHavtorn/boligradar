"""The shared access to the open map services of the authorities (WFS), which tell what is at a point."""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from itertools import batched
from typing import Any, NamedTuple

import httpx2
import shapely

from boligradar.model import Point
from boligradar.registers.base import UNEXPECTED_FORM, Unavailable
from boligradar.registers.coordinates import to_metres
from boligradar.registers.courier import Courier
from boligradar.registers.shapes import Ring, distance_to

_MOST = 100  # objects per question
_MOST_IN_BOXES = 1000  # objects per question about boxes
_BOXES = 20  # per question, because the service refuses a long one

type Box = tuple[float, float, float, float]  # west, south, east and north, in metres


class Layer(NamedTuple):
    name: str
    shape: str  # the column with the shape of an object
    columns: tuple[str, ...]  # what we need to know of an object


class MapService:
    """Asks one question at a time, so a service never gets two requests at once."""

    def __init__(
        self,
        name: str,
        url: str,
        transport: httpx2.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._courier = Courier(name, url, transport, sleep)

    def around(self, layer: Layer, point: Point, metres: int = 0) -> list[dict[str, Any]] | Unavailable:
        """The objects of a layer at the point, or within a distance of it.

        A layer of lines has nothing at a point. Check that a layer has areas before you use it here.
        """
        easting, northing = to_metres(*point)
        place = f"POINT({easting} {northing})"
        if metres:
            return self._ask(layer, f"DWITHIN({layer.shape},{place},{metres},meters)")
        return self._ask(layer, f"INTERSECTS({layer.shape},{place})")

    def distances(
        self, layer: Layer, point: Point, metres: int
    ) -> list[tuple[float, dict[str, Any]]] | Unavailable:
        """The areas within a distance of the point, and how far away each is. At the point it is 0."""
        with_shape = layer._replace(columns=(*layer.columns, layer.shape))
        here = to_metres(*point)
        where = f"DWITHIN({layer.shape},POINT({here[0]} {here[1]}),{metres},meters)"
        features = self._features(with_shape, {"cql_filter": where})
        if isinstance(features, Unavailable):
            return features
        try:
            return [(distance_to(here, _polygons(one["geometry"])), one["properties"]) for one in features]
        except (LookupError, TypeError, ValueError):
            return self.unreadable

    def containing(self, layer: Layer, point: Point) -> list[dict[str, Any]] | Unavailable:
        """The areas of a layer that hold the point, for a service that filters by a box only.

        Some services do not read `cql_filter`, and give the first objects of the layer instead. So this asks
        for the areas whose box holds the point, and keeps those whose shape holds it.
        """
        with_shape = layer._replace(columns=(*layer.columns, layer.shape))
        here = to_metres(*point)
        box = f"{here[0] - 1},{here[1] - 1},{here[0] + 1},{here[1] + 1},urn:ogc:def:crs:EPSG::25832"
        features = self._features(with_shape, {"bbox": box})
        if isinstance(features, Unavailable):
            return features
        try:
            inside = [one for one in features if distance_to(here, _polygons(one["geometry"])) == 0]
            return [one["properties"] for one in inside]
        except (LookupError, TypeError, ValueError):
            return self.unreadable

    def in_boxes(
        self, layer: Layer, boxes: Sequence[Box]
    ) -> list[tuple[shapely.Geometry, dict[str, Any]]] | Unavailable:
        """The areas or lines that share a point with a box, each with its shape. One can come twice."""
        with_shape = layer._replace(columns=(*layer.columns, layer.shape))
        found: list[tuple[shapely.Geometry, dict[str, Any]]] = []
        for some in batched(boxes, _BOXES):
            where = " OR ".join(f"BBOX({layer.shape},{','.join(f'{at:.1f}' for at in box)})" for box in some)
            features = self._features(with_shape, {"cql_filter": where}, _MOST_IN_BOXES)
            if isinstance(features, Unavailable):
                return features
            if len(features) == _MOST_IN_BOXES:  # The service leaves out the rest without a word.
                return Unavailable(f"{self._courier.name} has too many objects here for one answer.")
            try:
                shapes = shapely.make_valid([shapely.geometry.shape(one["geometry"]) for one in features])
            except UNEXPECTED_FORM:
                return self.unreadable
            found += zip(shapes, (one["properties"] for one in features), strict=True)
        return found

    def in_box(self, layer: Layer, box: Box) -> list[dict[str, Any]] | Unavailable:
        """The features that share a point with one box, each with its shape, as the service sent
        it, in the system of the registers. One can come twice when it crosses the box."""
        with_shape = layer._replace(columns=(*layer.columns, layer.shape))
        where = "BBOX({},{:.1f},{:.1f},{:.1f},{:.1f})".format(layer.shape, *box)
        features = self._features(with_shape, {"cql_filter": where}, _MOST_IN_BOXES)
        if isinstance(features, Unavailable):
            return features
        if len(features) == _MOST_IN_BOXES:  # The service leaves out the rest without a word.
            return Unavailable(f"{self._courier.name} has too many objects here for one answer.")
        return features

    def has_any(self, layer: Layer, column: str, number: int) -> bool | Unavailable:
        """Whether the layer has an object with this number in the column."""
        found = self._ask(layer, f"{column}={number}", most=1)
        return found if isinstance(found, Unavailable) else bool(found)

    def _ask(self, layer: Layer, where: str, most: int = _MOST) -> list[dict[str, Any]] | Unavailable:
        features = self._features(layer, {"cql_filter": where}, most)
        return features if isinstance(features, Unavailable) else [one["properties"] for one in features]

    def _features(
        self, layer: Layer, where: dict[str, str], most: int = _MOST
    ) -> list[dict[str, Any]] | Unavailable:
        """`where` is the filter: `cql_filter`, or `bbox` for a service that reads no other."""
        question = {
            "service": "WFS",
            "version": "2.0.0",
            "request": "GetFeature",
            "typeNames": layer.name,
            "propertyName": ",".join(layer.columns),
            "count": str(most),
            "outputFormat": "application/json",
            **where,
        }
        reply = self._courier.ask(question)
        return reply if isinstance(reply, Unavailable) else self._read(reply)

    def _read(self, reply: httpx2.Response) -> list[dict[str, Any]] | Unavailable:
        try:
            # A fault in the question comes as XML, also with status 200.
            return [{**one, "properties": dict(one["properties"])} for one in reply.json()["features"]]
        except (LookupError, TypeError, ValueError):
            return self.unreadable

    @property
    def unreadable(self) -> Unavailable:
        return self._courier.unreadable


def _polygons(shape: dict[str, Any]) -> list[list[Ring]]:
    """The polygons of an area in GeoJSON. Raises ValueError for another shape."""
    if shape["type"] not in ("Polygon", "MultiPolygon"):
        raise ValueError("not an area")
    polygons = [shape["coordinates"]] if shape["type"] == "Polygon" else shape["coordinates"]
    return [[[(at[0], at[1]) for at in ring] for ring in rings] for rings in polygons]
