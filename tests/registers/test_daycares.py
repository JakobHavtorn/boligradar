import httpx2
import pytest
from tests.registers.fake_datafordeler import FakeDatafordeler, live_service, needs_live_key

from boligradar.app.storage.road_store import daycares_of
from boligradar.registers.base import Found, Unavailable
from boligradar.registers.daycares import daycare_buildings
from boligradar.travel.network import NetworkError


def building(status, use="441", wkt="POINT (570000.0 6220000.0)"):
    return {"status": status, "byg021BygningensAnvendelse": use, "byg404Koordinat": wkt and {"wkt": wkt}}


def test_only_buildings_that_stand_count():
    rows = [building("6"), building("10"), building("3"), building("6", use="120"), building("6", wkt=None)]
    found = daycare_buildings(FakeDatafordeler({"BBR_Bygning": rows}).service)
    assert isinstance(found, Found)
    [point] = found.value
    assert point == pytest.approx((10.13, 56.12), abs=0.02)


def test_a_wrong_point_loses_only_itself():
    wrong = [building("6", wkt="POINT EMPTY"), building("6", wkt="POINT (99999999 99999999)")]
    found = daycare_buildings(FakeDatafordeler({"BBR_Bygning": [*wrong, building("6")]}).service)
    assert isinstance(found, Found)
    assert len(found.value) == 1
    assert isinstance(daycare_buildings(FakeDatafordeler({"BBR_Bygning": wrong}).service), Unavailable)


def test_a_network_needs_the_answer_only_when_there_is_a_key():
    assert daycares_of(FakeDatafordeler(key=None).service)() is None
    assert daycares_of(FakeDatafordeler({"BBR_Bygning": [building("6")]}).service)()
    with pytest.raises(NetworkError, match="refused the key"):
        daycares_of(FakeDatafordeler(replies=[httpx2.Response(401)]).service)()


@needs_live_key
def test_the_register_knows_thousands():
    found = daycare_buildings(live_service())
    assert isinstance(found, Found)
    assert len(found.value) > 6000
