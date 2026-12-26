from datetime import date
from decimal import Decimal

import pytest
from tests.search.homes import ids, subject

from boligradar.model import HomeType
from boligradar.search.evaluate import evaluate
from boligradar.search.fields import FIELDS, Field, Group, Kind
from boligradar.search.search import IfUnknown, Limit, Op, Region, Search, Sort


def search(*limits, **changes):
    return Search(name="Test", must=limits, **changes)


def limit(field, op, value, if_unknown=IfUnknown.FLAG):
    return Limit(field=field, op=op, value=value, if_unknown=if_unknown)


@pytest.mark.parametrize(
    ("one", "passing"),
    [
        (limit("rooms", Op.EQUAL, 4), [2]),
        (limit("rooms", Op.AT_MOST, 4), [1, 2]),
        (limit("rooms", Op.AT_LEAST, 4), [2, 3]),
        (limit("energy_label", Op.IN, ["A2015", "C"]), [1, 3]),
        (limit("energy_label", Op.NOT_IN, ["C"]), [1, 2]),
        (limit("rooms", Op.AT_MOST, None), [1, 2, 3]),
        (limit("energy_label", Op.IN, []), [1, 2, 3]),
    ],
)
def test_each_kind_of_limit(one, passing):
    homes = [
        subject(1, rooms=3, energy_label="A2015"),
        subject(2, rooms=4, energy_label="B"),
        subject(3, rooms=5, energy_label="C"),
    ]
    assert ids(evaluate(search(one), homes)) == passing


def test_yes_no_fields_are_never_unknown_when_they_are_no():
    garden = Field("garden", "Garden", Kind.YES_NO, Group.HOME, lambda one: one.calculated.get("garden"))
    homes = [
        subject(number, calculated={"garden": value}) for number, value in enumerate([True, False, None])
    ]
    fields = {**FIELDS, "garden": garden}
    result = evaluate(search(limit("garden", Op.EQUAL, True)), homes, fields)
    assert ids(result) == [0, 2]
    assert result.distributions["garden"].counts == [1, 1]


@pytest.mark.parametrize(
    ("if_unknown", "passing", "flagged"),
    [(IfUnknown.FLAG, [1], ["rooms"]), (IfUnknown.KEEP, [1], []), (IfUnknown.EXCLUDE, [], [])],
)
def test_an_unknown_value_follows_the_users_choice(if_unknown, passing, flagged):
    result = evaluate(search(limit("rooms", Op.AT_LEAST, 4, if_unknown)), [subject(1)])
    assert ids(result) == passing
    assert [key for match in result.matches for key in match.unknown] == flagged
    assert result.limits[0].unknown == 1


def test_each_limit_counts_the_homes_that_it_alone_rules_out():
    homes = [subject(1, rooms=2, price=9), subject(2, rooms=2, price=1), subject(3, rooms=5, price=1)]
    result = evaluate(search(limit("rooms", Op.AT_LEAST, 4), limit("price", Op.AT_MOST, 5)), homes)
    assert [effect.ruled_out for effect in result.limits] == [2, 1]
    assert ids(result) == [3]


def test_calculated_fields():
    home = subject(1, price=3_000_000, living_area=120, posted=date(2026, 5, 22))
    assert FIELDS["price_per_m2"].read(home) == Decimal(25_000)
    assert FIELDS["days_on_market"].read(home) == Decimal(10)
    assert FIELDS["price_per_m2"].read(subject(1, price=3_000_000)) is None
    assert FIELDS["days_on_market"].read(subject(1)) is None


def test_regions_and_home_types():
    homes = [
        subject(1, postcode="8000"),
        subject(2, postcode="8700", areas=["municipality:615"]),
        subject(3, postcode="5700"),
        subject(4, postcode="8000", home_type=HomeType.TERRACED_HOUSE),
    ]
    regions = (Region(name="A", postcodes=("8000",)), Region(name="B", municipalities=("615",)))
    result = evaluate(search(regions=regions), homes)
    assert ids(result) == [1, 2, 4]
    assert result.regions == [2, 1]
    assert ids(evaluate(search(regions=regions, home_types={HomeType.HOUSE}), homes)) == [1, 2]
    assert ids(evaluate(search(), homes)) == [1, 2, 3, 4]


@pytest.mark.parametrize(
    ("sort", "order"),
    [
        (Sort(field="price"), [2, 1, 3]),
        (Sort(field="price", descending=True), [1, 2, 3]),
        (Sort(field="energy_label"), [2, 1, 3]),
    ],
)
def test_unknown_values_sort_last(sort, order):
    homes = [subject(3), subject(1, price=20, energy_label="B"), subject(2, price=10, energy_label="A2015")]
    assert ids(evaluate(search(sort=sort), homes)) == order


def test_the_chart_covers_the_homes_and_the_typical_range():
    prices = [1_000_000] * 30 + [9_000_000] * 30 + [90_000_000]
    homes = [subject(number, price=price) for number, price in enumerate(prices)] + [subject(99)]
    chart = evaluate(search(limit("price", Op.AT_MOST, None)), homes).distributions["price"]
    assert (chart.low, chart.high) == (Decimal(0), Decimal(9_000_000))
    assert sum(chart.counts) == 61
    assert chart.unknown == 1


def test_the_chart_of_a_category_has_one_bar_per_option():
    homes = [subject(1, energy_label="A2020"), subject(2, energy_label="G"), subject(3, energy_label="G")]
    chart = evaluate(search(limit("energy_label", Op.IN, ["G"])), homes).distributions["energy_label"]
    assert (chart.counts[0], chart.counts[-1]) == (1, 2)
