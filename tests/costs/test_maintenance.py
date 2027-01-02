from decimal import Decimal

import pytest
from tests.homes import subject

from boligradar.costs.maintenance import COMPONENTS, Line, MaintenanceRates, estimate_maintenance
from boligradar.model import HomeType, in_english, unkeyed

RATES = MaintenanceRates()


def estimate(components=COMPONENTS, rates=RATES, **home):
    return estimate_maintenance(subject(**home).home, rates, 2026, components)


@pytest.mark.parametrize(
    ("home", "yearly"),
    [
        ({"living_area": 100, "build_year": 2020}, 9_000),
        ({"living_area": 100, "build_year": 1976}, 13_000),
        ({"living_area": 100, "build_year": 1800}, 17_000),
        ({"living_area": 100, "build_year": 2020, "home_type": HomeType.TERRACED_HOUSE}, 7_000),
        # The association pays for the building, so its age adds nothing.
        ({"living_area": 100, "build_year": 1900, "home_type": HomeType.APARTMENT}, 5_925),
    ],
)
def test_the_amount_follows_area_type_and_age(home, yearly):
    assert estimate(**home).yearly == Decimal(yearly)


def test_the_defaults_agree_with_the_advice_they_come_from():
    assert 12_000 <= estimate(living_area=90, build_year=1970).yearly <= 18_000


def test_each_line_gives_its_reason():
    lines = estimate(living_area=100, build_year=1976).lines
    assert [in_english(line.label) for line in lines] == ["Upkeep", "Age"]
    assert "1976" in in_english(lines[1].reason)


def test_an_unknown_build_year_assumes_an_age_and_says_so():
    result = estimate(living_area=100)
    assert result.missing == ["build_year"]
    assert result.yearly == Decimal(13_000)


def test_an_apartment_needs_no_build_year():
    result = estimate(living_area=100, home_type=HomeType.APARTMENT)
    assert result.missing == []
    assert "the inside of an apartment" in in_english(result.lines[0].reason)


def test_an_unknown_area_gives_no_estimate_and_not_zero():
    result = estimate(build_year=1976)
    assert (result.yearly, result.monthly) == (None, None)
    assert result.missing == ["living_area"]


def test_the_user_can_change_a_rate():
    rates = RATES.model_copy(update={"house_per_m2": Decimal(200)})
    assert estimate(rates=rates, living_area=100, build_year=2020).yearly == Decimal(20_000)


def test_a_new_component_needs_no_other_change():
    def pool(home, rates, year):
        return Line(unkeyed("Pool"), Decimal(5_000), unkeyed("a pool"))

    result = estimate(components=[*COMPONENTS, pool], living_area=100, build_year=2020)
    assert result.yearly == Decimal(14_000)
