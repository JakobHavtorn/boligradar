from decimal import Decimal

from boligradar.costs.monthly import monthly_cost
from boligradar.model import HomeType, in_english


def house_cost(*amounts, **options):
    return monthly_cost(HomeType.HOUSE, *amounts, **options)


def test_all_parts_known():
    cost = house_cost(Decimal(12_000), Decimal(3_000), Decimal(1_000), Decimal(900))
    assert cost.total == Decimal(16_900)
    assert cost.missing == []


def test_one_unknown_part_makes_the_total_unknown():
    cost = house_cost(Decimal(12_000), None, Decimal(1_000), Decimal(900))
    assert cost.total is None
    assert cost.known == Decimal(13_900)
    assert [in_english(one) for one in cost.missing] == ["Owner cost (ejerudgift)"]


def test_no_payment_is_known_and_not_missing():
    assert monthly_cost(
        HomeType.HOUSE, Decimal(0), Decimal(3_000), Decimal(1_000), Decimal(900)
    ).total == Decimal(4_900)


def test_a_search_can_leave_out_heating():
    cost = monthly_cost(
        HomeType.HOUSE, Decimal(12_000), Decimal(3_000), Decimal(1_000), None, counts_heating=False
    )
    assert (cost.total, cost.missing) == (Decimal(16_000), [])


def test_an_owner_cost_that_no_listing_states_is_an_estimate():
    known = Decimal(12_000), Decimal(3_000), Decimal(1_000), Decimal(900)
    marks = [house_cost(*known, is_owner_cost_stated=one).parts[1].is_estimate for one in (True, False)]
    assert marks == [False, True]


def test_a_plot_never_looks_cheaper_than_a_home():
    cost = monthly_cost(HomeType.PLOT, Decimal(5_000), Decimal(500), Decimal(0), None)
    assert (cost.total, cost.known) == (None, Decimal(5_500))
    assert [in_english(one) for one in cost.missing] == ["The house to build"]
