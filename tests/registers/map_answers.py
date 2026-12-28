"""Stands in for the map services of the authorities. It sends no request."""

import httpx2

from boligradar.model import Site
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
        return httpx2.Response(200, json={"features": [{"properties": one} for one in objects]})
