from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from tests.homes import ids, subject

from boligradar.model import HomeType, IfUnknown, MissingPage, PerhapsGone, unkeyed
from boligradar.search.evaluate import evaluate, failures
from boligradar.search.fields import FIELDS, Field, Group, Kind
from boligradar.search.search import Limit, Op, Region, Search, Sort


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
    garden = Field(
        "garden", unkeyed("Garden"), Kind.YES_NO, Group.HOME, lambda one: one.calculated.get("garden")
    )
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


@pytest.mark.parametrize("if_unknown", IfUnknown)
def test_a_limit_does_not_rule_on_a_home_that_it_does_not_apply_to(if_unknown):
    homes = [
        subject(1, plot_size=300),
        subject(2, plot_size=900),
        subject(3, home_type=HomeType.APARTMENT, plot_size=300),
    ]
    one = search(limit("plot_size", Op.AT_LEAST, 600, if_unknown), home_types=frozenset(HomeType))
    result = evaluate(one, homes)
    assert ids(result) == [2, 3]
    assert result.limits[0] == (1, 0)
    assert result.matches[1].unknown == []
    assert failures(one, homes[2]) == []
    # The chart counts the homes that can have a plot.
    spread = result.distributions["plot_size"]
    assert (sum(spread.counts), spread.unknown, spread.not_applicable) == (2, 0, 1)


@pytest.mark.parametrize("descending", [False, True])
def test_homes_that_a_field_does_not_apply_to_are_last(descending):
    homes = [subject(1, home_type=HomeType.APARTMENT, plot_size=1), subject(2, plot_size=900)]
    sort = Sort(field="plot_size", descending=descending)
    assert ids(evaluate(search(home_types=frozenset(HomeType), sort=sort), homes)) == [2, 1]


def test_each_limit_counts_the_homes_that_it_alone_rules_out():
    homes = [subject(1, rooms=2, price=9), subject(2, rooms=2, price=1), subject(3, rooms=5, price=1)]
    result = evaluate(search(limit("rooms", Op.AT_LEAST, 4), limit("price", Op.AT_MOST, 5)), homes)
    assert [effect.ruled_out for effect in result.limits[:2]] == [2, 1]
    assert ids(result) == [3]


def test_a_home_gets_the_mark_only_after_two_misses_in_a_row():
    """What `Home.perhaps_gone` says, and that the default choice of a search shows such homes."""
    first_miss = datetime(2026, 5, 20, tzinfo=UTC)
    gone = subject(1, own=False, is_read=False, misses=2, first_miss=first_miss, missed_by="Nybolig")
    unsure = subject(2, own=False, is_read=False, misses=1, first_miss=first_miss, missed_by="Nybolig")
    listed = subject(3, own=False, is_read=False)
    assert gone.home.perhaps_gone == MissingPage(seller="Nybolig", since=first_miss, indexes=("source 1",))
    assert unsure.home.perhaps_gone is None  # one miss alone says nothing
    assert listed.home.perhaps_gone is None
    assert ids(evaluate(search(), [gone, unsure, listed])) == [1, 2, 3]


def test_the_search_hides_or_shows_a_home_that_is_perhaps_no_longer_for_sale():
    first_miss = datetime(2026, 5, 20, tzinfo=UTC)
    gone = subject(1, own=False, is_read=False, misses=2, first_miss=first_miss, missed_by="Nybolig")
    for choice in (PerhapsGone.MARK, PerhapsGone.SHOW):
        assert ids(evaluate(Search(name="Test", perhaps_gone=choice), [gone])) == [1]
    hidden = Search(name="Test", perhaps_gone=PerhapsGone.HIDE)
    assert ids(evaluate(hidden, [gone])) == []
    assert ids(evaluate(hidden, [gone], keep_all=True)) == [1]  # the user chose it by its tag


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


def costing(number, monthly=None, loan=None, at_least=None):
    known = {"monthly_cost": Decimal(at_least)} if at_least else {}
    values = {"monthly_cost": monthly, "loan": loan}
    return subject(
        number,
        calculated={key: None if value is None else Decimal(value) for key, value in values.items()},
        at_least=known,
    )


@pytest.mark.parametrize(
    ("budget", "passing"),
    [
        ({}, [1, 2, 3, 4]),
        ({"max_loan": 2_000}, [1, 3, 4]),
        ({"max_monthly_cost": 20}, [1, 3]),
        ({"max_monthly_cost": 20, "max_loan": 500}, [3]),
        ({"max_monthly_cost": 20, "if_unknown": "exclude"}, [1]),
    ],
)
def test_the_budget_hides_homes_over_a_limit(budget, passing):
    homes = [
        costing(1, monthly=10, loan=1_000),
        costing(2, monthly=30, loan=3_000),
        costing(3, at_least=15),
        costing(4, at_least=25),
    ]
    assert ids(evaluate(search(budget=budget), homes)) == passing


def test_a_hidden_home_says_which_limit_and_what_it_costs_at_least():
    wanted = search(limit("rooms", Op.AT_LEAST, 5), budget={"max_monthly_cost": 20})
    home = costing(1, at_least=25)
    assert ids(evaluate(wanted, [home], hidden=True)) == [1]
    [failure] = failures(wanted, home)
    assert (failure.limit.field, failure.value, failure.is_least) == ("monthly_cost", Decimal(25), True)


def test_an_unknown_value_that_hides_a_home_stays_unknown():
    wanted = search(budget={"max_monthly_cost": 20, "if_unknown": IfUnknown.EXCLUDE})
    [failure] = failures(wanted, costing(1, at_least=15))
    assert (failure.value, failure.is_least) == (None, False)


def test_a_number_below_its_limit_gives_the_number_too():
    [failure] = failures(search(limit("rooms", Op.AT_LEAST, 5)), subject(1, rooms=3))
    assert (failure.value, failure.is_least) == (Decimal(3), False)
