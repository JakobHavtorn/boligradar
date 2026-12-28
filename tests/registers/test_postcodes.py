import re

import httpx2
import pytest
from tests.registers.fake_datafordeler import FakeDatafordeler, live_service, needs_live_key

from boligradar.registers.base import Found, NotFound, Unavailable
from boligradar.registers.postcodes import PostcodeRegister

# Around the city hall of Aarhus.
SHAPE = (((10.17, 56.13), (10.24, 56.13), (10.24, 56.18), (10.17, 56.18), (10.17, 56.13)),)


def test_asks_with_the_shape_in_metres():
    fake = FakeDatafordeler({"DAGI_Postnummerinddeling": [{"postnummer": "8200"}, {"postnummer": "8000"}]})
    assert PostcodeRegister(fake.service).lookup([SHAPE]) == [Found(("8000", "8200"))]
    [(east, north)] = re.findall(r"intersects: {wkt: \"POLYGON\(\((\S+) (\S+?),", fake.questions[0])
    assert (float(east), float(north)) == pytest.approx((572_700, 6_221_200), abs=500)


def test_a_shape_in_the_sea_touches_nothing():
    assert PostcodeRegister(FakeDatafordeler().service).lookup([SHAPE]) == [NotFound()]


def test_a_fault_is_never_an_empty_answer():
    fake = FakeDatafordeler(replies=[httpx2.Response(400)])
    assert isinstance(PostcodeRegister(fake.service).lookup([SHAPE])[0], Unavailable)


def test_says_before_the_question_that_the_key_is_missing():
    assert "needs a key" in PostcodeRegister(FakeDatafordeler(key=None).service).problem
    assert PostcodeRegister(FakeDatafordeler().service).problem is None


@needs_live_key
def test_the_real_service_still_finds_the_postcodes():
    [found] = PostcodeRegister(live_service()).lookup([SHAPE])
    assert {"8000", "8200"} <= set(found.value)
    assert all(code.startswith("8") for code in found.value)
