import json
import os
from pathlib import Path

import httpx2
import pytest

from boligradar.registers.base import Found, NotFound, Unavailable
from boligradar.registers.bifrost import Bifrost
from boligradar.registers.postcodes import PostcodeRegister

LIVE_KEY_FILE = "BOLIGRADAR_LIVE_ADDRESS_KEY_FILE"
# Around the city hall of Aarhus.
SHAPE = (((10.17, 56.13), (10.24, 56.13), (10.24, 56.18), (10.17, 56.18), (10.17, 56.13)),)


def part(*codes, **changes):
    return {"matches": [{"meta": {"upstream": {"postcode": {"id": code}}}} for code in codes], **changes}


def ask(reply, key="key"):
    asked = []

    def answer(request):
        asked.append(json.loads(request.content))
        return reply

    register = PostcodeRegister(Bifrost(lambda: key, httpx2.MockTransport(answer), lambda seconds: None))
    [found] = register.lookup([SHAPE])
    return found, asked


def test_asks_each_part_of_the_country_with_the_shape_in_metres():
    reply = httpx2.Response(200, json=[part(), part("8200", "8000"), part("8000"), part(), part()])
    found, [question] = ask(reply)
    assert found == Found(("8000", "8200"))
    assert {one["input"]["id"] for one in question} == {"1081", "1082", "1083", "1084", "1085"}
    easting, northing = question[0]["within"]["geojson"]["coordinates"][0][0]
    assert (easting, northing) == pytest.approx((572_700, 6_221_200), abs=500)


def test_a_shape_in_the_sea_touches_nothing():
    assert ask(httpx2.Response(200, json=[part()] * 5))[0] == NotFound()


@pytest.mark.parametrize(
    "reply",
    [
        httpx2.Response(422),
        # A part without an answer could have postcodes, so the rest is not enough.
        httpx2.Response(200, json=[part("8000"), part(error="failed"), part(), part(), part()]),
        httpx2.Response(200, json=[{"matches": [{}]}]),
        httpx2.Response(200, json={"detail": "?"}),
    ],
)
def test_a_fault_is_never_an_empty_answer(reply):
    assert isinstance(ask(reply)[0], Unavailable)


def test_says_before_the_question_that_the_key_is_missing():
    assert "needs a key" in PostcodeRegister(Bifrost(lambda: None)).problem
    service = httpx2.MockTransport(lambda request: httpx2.Response(200, json={"matches": []}))
    assert PostcodeRegister(Bifrost(lambda: "key", service)).problem is None


@pytest.mark.skipif(LIVE_KEY_FILE not in os.environ, reason=f"set {LIVE_KEY_FILE} to call the real service")
def test_the_real_service_still_finds_the_postcodes():
    key = Path(os.environ[LIVE_KEY_FILE]).expanduser().read_text().strip()
    [found] = PostcodeRegister(Bifrost(lambda: key)).lookup([SHAPE])
    assert {"8000", "8200"} <= set(found.value)
    assert all(code.startswith("8") for code in found.value)
