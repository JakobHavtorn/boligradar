import httpx2
import pytest
from tests.registers.fake_datafordeler import FakeDatafordeler, live_service, needs_live_key

from boligradar.model import Area, AreaKind
from boligradar.registers.base import NotFound, Unavailable
from boligradar.registers.borders import BorderRegister

TOWN = Area(kind=AreaKind.POSTCODE, code="8000")
MUNICIPALITY = Area(kind=AreaKind.MUNICIPALITY, code="751")
SQUARE = "((500000 6206000, 501000 6206000, 501000 6207000, 500000 6207000, 500000 6206000))"
SPECK = "((502000 6206000, 502001 6206000, 502001 6206001, 502000 6206000))"


def fake(town=f"MULTIPOLYGON ({SQUARE})", replies=()):
    municipality = f"MULTIPOLYGON ({SQUARE}, {SQUARE}, {SPECK})"
    tables = {
        "DAGI_Postnummerinddeling": [{"postnummer": "8000", "geometri": {"wkt": town}}],
        "DAGI_Kommuneinddeling": [{"kommunekode": "0751", "geometri": {"wkt": municipality}}],
    }
    return FakeDatafordeler(tables, replies)


def test_finds_the_border_of_a_postcode_and_of_a_municipality():
    town, municipality = BorderRegister(fake().service).lookup([TOWN, MUNICIPALITY])
    [[ring]] = town.value
    assert ring[0] == pytest.approx((9.0, 55.999), abs=0.001)
    assert len(ring) == 5
    # An island that is too small to see is left out.
    assert len(municipality.value) == 2


def test_an_area_that_the_register_does_not_have_is_not_found():
    unknown = Area(kind=AreaKind.POSTCODE, code="0001")
    assert BorderRegister(fake().service).lookup([unknown]) == [NotFound()]


@pytest.mark.parametrize("service", [fake("LINESTRING (0 0, 1 1)"), fake(replies=[httpx2.Response(401)])])
def test_after_a_fault_the_rest_waits(service):
    answers = BorderRegister(service.service).lookup([TOWN, MUNICIPALITY])
    assert all(isinstance(answer, Unavailable) for answer in answers)
    assert len(service.requests) == 1


@needs_live_key
def test_the_real_service_still_has_the_borders():
    town, municipality, missing = BorderRegister(live_service()).lookup(
        [TOWN, MUNICIPALITY, Area(kind=AreaKind.POSTCODE, code="0001")]
    )
    for border in (town.value, municipality.value):
        longitudes, latitudes = zip(
            *(point for rings in border for ring in rings for point in ring), strict=True
        )
        # The city hall of Aarhus is inside the outer edges.
        assert min(longitudes) < 10.203 < max(longitudes)
        assert min(latitudes) < 56.152 < max(latitudes)
        assert 20 < len(longitudes) < 5_000
    assert missing == NotFound()
