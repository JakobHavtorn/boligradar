from decimal import Decimal

import pytest
from tests.buildings import buildings
from tests.homes import subject

from boligradar.model import (
    Hollow,
    Noise,
    NoiseLevel,
    Soil,
    SoilCase,
    SoilStatus,
    Water,
    WaterThreat,
    in_english,
)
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


def soil(*cases):
    return Soil(cases=cases, near=100, in_classified_area=True, report_url=None)


def case(*statuses, on_plot=True):
    return SoilCase(number="1", name="", statuses=statuses, nuance=None, distance=Decimal(5), on_plot=on_plot)


def test_warns_of_registered_soil_on_the_plot_only():
    v1, v2 = SoilStatus.SUSPECTED, SoilStatus.DOCUMENTED
    assert flags(soil=soil()) == []
    assert flags(soil=soil(case(v2, on_plot=False))) == []
    labels = [
        red_flags(subject(registers={"soil": soil(case(*one))}).home)[0].label for one in ([v1], [v1, v2])
    ]
    assert [in_english(one) for one in labels] == ["Contaminated soil?", "Contaminated soil"]


def test_warns_of_noise_from_the_step_above_the_limit():
    def noise(**sources):
        levels = {name: NoiseLevel(day=day, night=None, nearby=day) for name, day in sources.items()}
        quiet = dict.fromkeys(("road", "rail", "airport"), NoiseLevel(day=None, night=None, nearby=None))
        return Noise(**(quiet | levels), all_roads_mapped=True)

    assert flags(noise=noise(road=60, rail=60)) == []
    [flag] = red_flags(subject(registers={"noise": noise(road=65, airport=55)}).home)
    assert "roads is at least 65 dB" in " ".join(in_english(one) for one in flag.reason)
    assert "airport is at least 55 dB" in " ".join(in_english(one) for one in flag.reason)
    assert "railways" not in " ".join(in_english(one) for one in flag.reason)
