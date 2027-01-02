from decimal import Decimal

import pytest
from tests.buildings import buildings
from tests.homes import subject

from boligradar.costs.heating import HeatingRates, estimate_heating
from boligradar.model import Heating, HomeType, in_english

RATES = HeatingRates()


def estimate(heating=Heating.DISTRICT, **home):
    found = {"buildings": buildings(heating=heating)} if heating else {}
    return estimate_heating(subject(registers=found, **home).home, RATES)


def heat(cost):
    """The kWh of heat behind an estimate with district heating."""
    return cost.lines[0].yearly / RATES.district.per_kwh


def test_the_steps_from_the_area_to_the_amount():
    cost = estimate(living_area=100, energy_label="C")
    assert [(in_english(line.label), line.yearly) for line in cost.lines] == [
        ("District heating", Decimal("95") * 100 * Decimal("0.69")),
        ("Fixed fee", 4525),
    ]
    assert "95 kWh per m² in homes with energy label C, for 100 m², at 0,69 kr. per kWh" in in_english(
        cost.lines[0].reason
    )
    assert (cost.yearly, cost.missing) == (11_080, [])


def test_without_a_label_the_build_year_counts_and_the_reason_says_so():
    cost = estimate(living_area=100, build_year=1972)
    assert heat(cost) == 11_500
    assert "from about 1972, because the energy label is unknown" in in_english(cost.lines[0].reason)
    assert cost.missing == ["energy_label"]


def test_without_a_label_and_a_year_the_home_is_typical():
    cost = estimate(living_area=100)
    assert heat(cost) == 10_700
    assert cost.missing == ["energy_label", "build_year"]


def test_an_apartment_uses_less_and_pays_a_lower_fee():
    cost = estimate(living_area=100, energy_label="C", home_type=HomeType.APARTMENT)
    assert heat(cost) == Decimal("86.45") * 100
    assert cost.lines[1].yearly == 3336


@pytest.mark.parametrize(
    ("home", "missing"),
    [
        ({"heating": None, "living_area": 100}, ["heating"]),
        ({}, ["living_area"]),
        # We know the kind, but we have no price for it.
        ({"heating": Heating.OTHER, "living_area": 100}, []),
        ({"heating": Heating.NONE, "living_area": 100}, []),
    ],
)
def test_too_few_facts_is_unknown_and_never_zero(home, missing):
    cost = estimate(**home)
    assert (cost.lines, cost.missing, cost.yearly, cost.monthly) == ([], missing, None, None)


def test_a_better_label_never_costs_more():
    labels = ["A2020", "A2015", "A2010", "A", "B", "C", "D", "E", "F", "G"]
    costs = [estimate(living_area=100, energy_label=label).yearly for label in labels]
    assert costs == sorted(costs)


@pytest.mark.parametrize(
    ("home", "kwh"),
    [
        # The standard house and apartment of Energistyrelsen, https://ens.dk/media/6560/download
        ({"living_area": 125}, 13_400),
        ({"living_area": 80, "home_type": HomeType.APARTMENT}, 7_800),
        # Figure 4 there: houses of 100 to 200 m² by build year, with 140 m² as their size.
        ({"living_area": 140, "build_year": 1950}, 18_400),
        ({"living_area": 140, "build_year": 1970}, 16_100),
        ({"living_area": 140, "build_year": 1990}, 13_700),
        ({"living_area": 140, "build_year": 2010}, 11_600),
    ],
)
def test_the_heat_agrees_with_official_statistics(home, kwh):
    assert float(heat(estimate(**home))) == pytest.approx(kwh, rel=0.02)


@pytest.mark.parametrize(
    ("heating", "kr"),
    [
        (Heating.DISTRICT, 16_960),
        (Heating.HEAT_PUMP, 10_768),
        (Heating.GAS, 20_422),
        (Heating.OIL, 35_685),
        (Heating.ELECTRIC, 35_534),
        (Heating.SOLID, 17_723),
    ],
)
def test_the_prices_agree_with_the_examples_they_come_from(heating, kr):
    """A house that needs 18,100 kWh. Only district heating has its fixed fee in the example."""
    price = RATES.price_of(heating)
    yearly = 18_100 * price.per_kwh + (price.yearly if heating is Heating.DISTRICT else 0)
    assert float(yearly) == pytest.approx(kr, rel=0.01)
