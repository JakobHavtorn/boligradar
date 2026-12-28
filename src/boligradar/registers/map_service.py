"""The shared access to the open map services of the authorities (WFS), which tell what is at a point."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any, NamedTuple

import httpx2

from boligradar.model import Point
from boligradar.registers.base import USER_AGENT, Unavailable
from boligradar.registers.coordinates import to_metres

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

    def has_any(self, layer: Layer, column: str, number: int) -> bool | Unavailable:
        """Whether the layer has an object with this number in the column."""
        found = self._ask(layer, f"{column}={number}", most=1)
        return found if isinstance(found, Unavailable) else bool(found)

    def _ask(self, layer: Layer, where: str, most: int = _MOST) -> list[dict[str, Any]] | Unavailable:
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
                    return self._objects(reply)
                problem = Unavailable(f"{self.name} answered {reply.status_code}.")
        return problem

    def _objects(self, reply: httpx2.Response) -> list[dict[str, Any]] | Unavailable:
        if reply.status_code != 200:
            return Unavailable(f"{self.name} answered {reply.status_code}.")
        try:
            # A fault in the question comes as XML, also with status 200.
            return [dict(one["properties"]) for one in reply.json()["features"]]
        except (LookupError, TypeError, ValueError):
            return self.unreadable

    @property
    def unreadable(self) -> Unavailable:
        return Unavailable(f"{self.name} gave an answer that we cannot read.")
