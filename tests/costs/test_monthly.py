from decimal import Decimal

from boligradar.costs.monthly import monthly_cost


def test_all_parts_known():
    cost = monthly_cost(Decimal(12_000), Decimal(3_000), Decimal(1_000))
    assert cost.total == Decimal(16_000)
    assert cost.missing == []


def test_one_unknown_part_makes_the_total_unknown():
    cost = monthly_cost(Decimal(12_000), None, Decimal(1_000))
    assert cost.total is None
    assert cost.known == Decimal(13_000)
    assert cost.missing == ["Owner cost (ejerudgift)"]


def test_no_payment_is_known_and_not_missing():
    assert monthly_cost(Decimal(0), Decimal(3_000), Decimal(1_000)).total == Decimal(4_000)
