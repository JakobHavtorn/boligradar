"""The shared access to the open map services of the authorities (WFS), which tell what is at a point."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any, NamedTuple

import httpx2

from boligradar.model import Point
from boligradar.registers.base import USER_AGENT, Unavailable
from boligradar.registers.coordinates import to_metres
from boligradar.registers.shapes import Ring, distance_to

_TRIES = 3
_MOST = 100  # objects per question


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
        self.name = name
        self._url = url
        self._transport = transport
        self._sleep = sleep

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
        features = self._features(with_shape, where)
        if isinstance(features, Unavailable):
            return features
        try:
            return [(distance_to(here, _polygons(one["geometry"])), one["properties"]) for one in features]
        except (LookupError, TypeError, ValueError):
            return self.unreadable

    def has_any(self, layer: Layer, column: str, number: int) -> bool | Unavailable:
        """Whether the layer has an object with this number in the column."""
        found = self._ask(layer, f"{column}={number}", most=1)
        return found if isinstance(found, Unavailable) else bool(found)

    def _ask(self, layer: Layer, where: str, most: int = _MOST) -> list[dict[str, Any]] | Unavailable:
        features = self._features(layer, where, most)
        return features if isinstance(features, Unavailable) else [one["properties"] for one in features]

    def _features(self, layer: Layer, where: str, most: int = _MOST) -> list[dict[str, Any]] | Unavailable:
        question = {
            "service": "WFS",
            "version": "2.0.0",
            "request": "GetFeature",
            "typeNames": layer.name,
            "propertyName": ",".join(layer.columns),
            "count": str(most),
            "outputFormat": "application/json",
            "cql_filter": where,
        }
        problem = Unavailable(f"{self.name} did not answer.")
        with httpx2.Client(headers={"User-Agent": USER_AGENT}, timeout=40, transport=self._transport) as http:
            for attempt in range(_TRIES):
                if attempt:
                    self._sleep(2.0**attempt)
                try:
                    reply = http.get(self._url, params=question)
                except httpx2.HTTPError as error:
                    problem = Unavailable(f"{self.name} did not answer ({type(error).__name__}).")
                    continue
                if reply.status_code < 500:
                    return self._read(reply)
                problem = Unavailable(f"{self.name} answered {reply.status_code}.")
        return problem

    def _read(self, reply: httpx2.Response) -> list[dict[str, Any]] | Unavailable:
        if reply.status_code != 200:
            return Unavailable(f"{self.name} answered {reply.status_code}.")
        try:
            # A fault in the question comes as XML, also with status 200.
            return [{**one, "properties": dict(one["properties"])} for one in reply.json()["features"]]
        except (LookupError, TypeError, ValueError):
            return self.unreadable

    @property
    def unreadable(self) -> Unavailable:
        return Unavailable(f"{self.name} gave an answer that we cannot read.")


def _polygons(shape: dict[str, Any]) -> list[list[Ring]]:
    """The polygons of an area in GeoJSON. Raises ValueError for another shape."""
    if shape["type"] not in ("Polygon", "MultiPolygon"):
        raise ValueError("not an area")
    polygons = [shape["coordinates"]] if shape["type"] == "Polygon" else shape["coordinates"]
    return [[[(at[0], at[1]) for at in ring] for ring in rings] for rings in polygons]
