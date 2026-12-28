from decimal import Decimal

import pytest
from tests.buildings import buildings
from tests.homes import subject

from boligradar.model import Hollow, Water, WaterThreat
from boligradar.search.red_flags import red_flags


def flags(water=None, **registers):
    known = registers | ({"water": water} if water else {})
    return [flag.key for flag in red_flags(subject(registers=known).home)]


def water(depth=None, rain=50, threats=()):
    hollow = depth and Hollow(depth=Decimal(depth), rain=Decimal(rain), area=Decimal(100))
    return Water(hollow=hollow, threats=threats, municipality_has_marks=True)


def test_a_home_that_is_not_checked_has_no_flag():
    assert flags() == []


def test_warns_of_what_the_municipality_has_marked():
    assert flags(water(threats=(WaterThreat.FLOOD, WaterThreat.EROSION))) == ["flood", "erosion"]


@pytest.mark.parametrize(
    ("depth", "rain", "expected"),
    [("0.3", 100, ["hollow"]), ("0.29", 100, []), ("2", 101, []), (None, 0, [])],
)
def test_warns_of_a_deep_hollow_that_fills_easily(depth, rain, expected):
    assert flags(water(depth, rain)) == expected


@pytest.mark.parametrize("can_have", [True, False])
def test_warns_of_a_roof_that_can_have_asbestos(can_have):
    found = buildings(can_have_asbestos_roof=can_have)
    assert flags(buildings=found) == ["asbestos"] * can_have
