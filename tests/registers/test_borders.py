import json
import os
from pathlib import Path

import httpx2
import pytest

from boligradar.model import Area, AreaKind
from boligradar.registers.base import NotFound, Unavailable
from boligradar.registers.bifrost import Bifrost
from boligradar.registers.borders import BorderRegister

LIVE_KEY_FILE = "BOLIGRADAR_LIVE_ADDRESS_KEY_FILE"
TOWN = Area(kind=AreaKind.POSTCODE, code="8000")
MUNICIPALITY = Area(kind=AreaKind.MUNICIPALITY, code="751")
RING = [[500000, 6206000], [501000, 6206000], [501000, 6207000], [500000, 6206000]]


def match(target, code, kind="Polygon", coordinates=(RING,)):
    return {
        "geometry": {"srid": 25832, "geojson": {"type": kind, "coordinates": list(coordinates)}},
        "meta": {"upstream": {target: {"id": code}}},
    }


def ask(areas, *replies):
    """The answers, and the questions that the service got."""
    asked, waiting = [], list(replies)

    def answer(request):
        asked.append(json.loads(request.content))
        return waiting.pop(0)

    register = BorderRegister(Bifrost(lambda: "key", httpx2.MockTransport(answer), lambda seconds: None))
    return register.lookup(areas), asked


def found(*matches):
    return httpx2.Response(200, json={"matches": list(matches)})


def test_finds_the_border_of_a_postcode_and_of_a_municipality():
    islands = match("kommune", "0751", "MultiPolygon", [[RING], [RING]])
    (town, municipality), asked = ask([TOWN, MUNICIPALITY], found(match("postcode", "8000")), found(islands))
    [[ring]] = town.value
    assert ring[0] == pytest.approx((9.0, 55.999), abs=0.001)
    assert len(ring) == 4
    assert len(municipality.value) == 2
    assert [(one["target"], one["input"]) for one in asked] == [("postcode", "8000"), ("kommune", "0751")]


@pytest.mark.parametrize("matches", [[], [match("postcode", "8001")]])
def test_another_area_is_not_the_answer(matches):
    assert ask([TOWN], found(*matches))[0] == [NotFound()]


@pytest.mark.parametrize(
    "reply", [found({}), found(match("postcode", "8000", "Point")), httpx2.Response(401)]
)
def test_after_a_fault_the_rest_waits(reply):
    answers, asked = ask([TOWN, MUNICIPALITY], reply)
    assert all(isinstance(answer, Unavailable) for answer in answers)
    assert len(asked) == 1


@pytest.mark.skipif(LIVE_KEY_FILE not in os.environ, reason=f"set {LIVE_KEY_FILE} to call the real service")
def test_the_real_service_still_has_the_borders():
    key = Path(os.environ[LIVE_KEY_FILE]).expanduser().read_text().strip()
    town, municipality, missing = BorderRegister(Bifrost(lambda: key)).lookup(
        [TOWN, MUNICIPALITY, Area(kind=AreaKind.POSTCODE, code="0001")]
    )
    for border in (town.value, municipality.value):
        longitudes, latitudes = zip(
            *(point for rings in border for ring in rings for point in ring), strict=True
        )
        # The city hall of Aarhus is inside the outer edges.
        assert min(longitudes) < 10.203 < max(longitudes)
        assert min(latitudes) < 56.152 < max(latitudes)
    assert missing == NotFound()
