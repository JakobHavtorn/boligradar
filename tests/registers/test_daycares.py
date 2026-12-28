import httpx2
import pytest
from tests.registers.fake_datafordeler import FakeDatafordeler, live_service, needs_live_key

from boligradar.registers.daycares import daycare_buildings


def building(status, use="441", wkt="POINT (570000.0 6220000.0)"):
    return {"status": status, "byg021BygningensAnvendelse": use, "byg404Koordinat": wkt and {"wkt": wkt}}


def test_only_buildings_that_stand_count():
    rows = [building("6"), building("10"), building("3"), building("6", use="120"), building("6", wkt=None)]
    found = daycare_buildings(FakeDatafordeler({"BBR_Bygning": rows}).service)
    assert found is not None
    [point] = found
    assert point == pytest.approx((10.13, 56.12), abs=0.02)


def test_without_an_answer_nobody_can_tell():
    assert daycare_buildings(FakeDatafordeler(key=None).service) is None
    assert daycare_buildings(FakeDatafordeler(replies=[httpx2.Response(401)]).service) is None


@needs_live_key
def test_the_register_knows_thousands():
    assert len(daycare_buildings(live_service()) or []) > 6000
