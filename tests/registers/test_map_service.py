import httpx2
import pytest

from boligradar.registers.base import USER_AGENT, Unavailable
from boligradar.registers.map_service import Layer, MapService

LAYER = Layer("test:areas", "shape", ("name", "size"))
POINT = (10.2030, 56.1525)


def service(*replies):
    """A service that gives these replies in turn, with the requests and the pauses that it got."""
    waiting = list(replies)
    requests: list[httpx2.Request] = []
    pauses: list[float] = []

    def answer(request):
        requests.append(request)
        reply = waiting.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    found = MapService("Testkort", "https://map.example/wfs", httpx2.MockTransport(answer), pauses.append)
    return found, requests, pauses


def features(*objects):
    return httpx2.Response(200, json={"features": [{"properties": one} for one in objects]})


def test_asks_about_a_point_in_the_coordinates_of_the_registers():
    maps, requests, _ = service(features({"name": "a", "size": 1}))
    assert maps.around(LAYER, POINT) == [{"name": "a", "size": 1}]
    question = requests[0].url.params
    name, _, place = question["cql_filter"].partition("(shape,POINT(")
    easting, northing = map(float, place.rstrip(")").split())
    assert name == "INTERSECTS"
    assert (easting, northing) == pytest.approx((574_760, 6_223_760), abs=100)
    assert question["propertyName"] == "name,size"
    assert requests[0].headers["User-Agent"] == USER_AGENT


def test_asks_within_a_distance():
    maps, requests, _ = service(features())
    assert maps.around(LAYER, POINT, 500) == []
    assert requests[0].url.params["cql_filter"].startswith("DWITHIN(shape,POINT(")
    assert requests[0].url.params["cql_filter"].endswith(",500,meters)")


def test_tells_whether_a_layer_has_an_object_with_a_number():
    maps, requests, _ = service(features({"name": "a"}), features())
    assert maps.has_any(LAYER, "komnr", 751) is True
    assert maps.has_any(LAYER, "komnr", 850) is False
    assert requests[0].url.params["cql_filter"] == "komnr=751"


def test_tries_again_with_longer_pauses():
    maps, _, pauses = service(httpx2.ConnectError("down"), httpx2.Response(503), features())
    assert maps.around(LAYER, POINT) == []
    assert pauses == [2, 4]


@pytest.mark.parametrize(
    "replies",
    [
        [httpx2.ConnectError("down")] * 3,
        [httpx2.Response(500)] * 3,
        [httpx2.Response(400)],
        # This is how the services answer a question that they do not understand.
        [httpx2.Response(200, text="<ows:ExceptionReport/>")],
        [httpx2.Response(200, json={"other": []})],
    ],
)
def test_a_fault_is_never_an_empty_answer(replies):
    maps, _, _ = service(*replies)
    answer = maps.around(LAYER, POINT)
    assert isinstance(answer, Unavailable)
    assert answer.reason.startswith("Testkort ")
