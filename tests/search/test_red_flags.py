from datetime import UTC, datetime
from decimal import Decimal

import pytest
from tests.homes import subject

from boligradar.model import Checked, Hollow, Surroundings, Water, WaterThreat
from boligradar.search.red_flags import red_flags


def flags(water):
    checked = water and Checked[Water](looked_up=datetime(2026, 1, 1, tzinfo=UTC), found=water)
    home = subject().home.model_copy(update={"surroundings": Surroundings(water=checked)})
    return [flag.key for flag in red_flags(home)]


def water(depth=None, rain=50, threats=()):
    hollow = depth and Hollow(depth=Decimal(depth), rain=Decimal(rain), area=Decimal(100))
    return Water(hollow=hollow, threats=threats, municipality_has_marks=True)


def test_a_home_that_is_not_checked_has_no_flag():
    assert flags(None) == []


def test_warns_of_what_the_municipality_has_marked():
    assert flags(water(threats=(WaterThreat.FLOOD, WaterThreat.EROSION))) == ["flood", "erosion"]


@pytest.mark.parametrize(
    ("depth", "rain", "expected"),
    [("0.3", 100, ["hollow"]), ("0.29", 100, []), ("2", 101, []), (None, 0, [])],
)
def test_warns_of_a_deep_hollow_that_fills_easily(depth, rain, expected):
    assert flags(water(depth, rain)) == expected
