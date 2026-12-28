"""Stands in for the map services of the authorities. It sends no request."""

import httpx2

from boligradar.model import Site
from boligradar.registers.coordinates import to_metres
from boligradar.registers.map_service import MapService

# An invented address, at the town hall of Aarhus.
SITE = Site(
    street="Prøvevej 4, 1. th.",
    postcode="8000",
    municipality="751",
    point=(10.2030, 56.1525),
    register_id="dwelling",
    is_house_number=False,
)


def square(east_by, size=20):
    """A square area, with its nearest side so many metres east of `SITE`. Less than 0 is around it."""
    east, north = to_metres(*SITE.point)
    west, south = east + east_by, north - size / 2
    corners = [(0, 0), (size, 0), (size, size), (0, size), (0, 0)]
    return {"type": "MultiPolygon", "coordinates": [[[(west + x, south + y) for x, y in corners]]]}


class MapAnswers:
    """Answers with the given objects by layer, and keeps the questions."""

    def __init__(self, **layers):
        """The name of a layer without its prefix, with its objects or a function of the question."""
        self.layers = layers
        self.asked = []
        self.service = MapService("Testkort", "https://map.example/wfs", httpx2.MockTransport(self._answer))

    def _answer(self, request):
        question = dict(request.url.params)
        self.asked.append(question)
        objects = self.layers.get(question["typeNames"].partition(":")[2], [])
        if callable(objects):
            objects = objects(question)
        features = [{"properties": one, "geometry": one.get("geometry")} for one in objects]
        return httpx2.Response(200, json={"features": features})
