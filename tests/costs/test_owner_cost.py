from decimal import Decimal

import pytest
from tests.homes import subject

from boligradar.costs.owner_cost import FixedCosts, estimate_owner_cost, owner_cost_remarks
from boligradar.model import HomeType, Valuation, in_english

COSTS = FixedCosts(insurance=Decimal(6_000), other=Decimal(3_000))


def home(value=5_000_000, home_type=HomeType.HOUSE, owner_cost=None, **changes):
    valuation = Valuation(
        year=2024,
        property_value=Decimal(value),
        land_value=Decimal(2_000_000),
        **{"is_from_old_system": False, "is_indexed": False, "has_own_land": True} | changes,
        land_tax_rate=Decimal("7.4"),
        tax_year=2026,
    )
    return subject(home_type=home_type, owner_cost=owner_cost, registers={"valuation": valuation}).home


def test_the_taxes_are_of_80_percent_of_the_valuation():
    estimate = estimate_owner_cost(home(), COSTS)
    assert [line.yearly for line in estimate.lines] == [20_400, 11_840, 6_000, 3_000]
    assert estimate.monthly == Decimal(41_240) / 12


def test_a_plot_costs_its_land_tax_only():
    estimate = estimate_owner_cost(home(home_type=HomeType.PLOT), COSTS)
    assert [line.yearly for line in estimate.lines] == [11_840]


def test_a_value_above_the_limit_has_the_higher_rate_for_the_part_above():
    """80% of 15 million is 12 million, which is 2,993,000 above the limit of 9,007,000 kr."""
    [value_tax, *_] = estimate_owner_cost(home(15_000_000), COSTS).lines
    assert value_tax.yearly == Decimal("45935.7") + 41_902


@pytest.mark.parametrize(
    "changes",
    [
        {"home_type": HomeType.APARTMENT},
        {"home_type": HomeType.COOPERATIVE_HOME},
        {"is_from_old_system": True},
        {"has_own_land": False},
    ],
)
def test_no_estimate_when_a_part_of_the_cost_is_unknown(changes):
    assert estimate_owner_cost(home(**changes), COSTS).monthly is None
    assert estimate_owner_cost(subject().home, COSTS).monthly is None


@pytest.mark.parametrize(
    ("stated", "words"),
    [(2_000, "1.400 kr. a month less"), (3_000, None), (6_000, "2.600 kr. a month more"), (None, None)],
)
def test_a_stated_cost_far_from_the_estimate_gets_a_remark(stated, words):
    """The estimate is 3,437 kr. a month."""
    one = home(owner_cost=stated)
    remarks = owner_cost_remarks(one, estimate_owner_cost(one, COSTS))
    assert [words in in_english(remark.text) for remark in remarks] == ([True] if words else [])
