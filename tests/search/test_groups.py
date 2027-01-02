from dataclasses import replace
from decimal import Decimal

import pytest
from tests.homes import subject

from boligradar.model import HOME, HomeType, StopPlace, Travel, Trip, unkeyed
from boligradar.search.evaluate import evaluate
from boligradar.search.fields import FIELDS, Field, Group, Kind
from boligradar.search.groups import REGION, group_homes, problem_with, round_borders
from boligradar.search.search import Limit, Op, Region, Search

ALL_TYPES = frozenset(HomeType)
SQUARE = ((10.0, 56.0), (10.1, 56.0), (10.1, 56.1), (10.0, 56.1))


def grouped(homes, by, borders=(), fields=FIELDS, **changes):
    search = Search(name="Test", home_types=ALL_TYPES, **changes)
    matches = evaluate(search, homes, fields).matches
    return group_homes(search, homes, matches, by, [Decimal(one) for one in borders], fields)


def contents(grouping):
    return {group.key: [match.subject.home.id for match in group.matches] for group in grouping.groups}


def median_of(group, field):
    return next(one for one in group.medians if one.field == field)


def test_a_home_inside_two_regions_counts_in_both():
    regions = (
        Region(name="Town", postcodes=("8000",)),
        Region(name="All", postcodes=("8000", "8700")),
        Region(name="Empty", postcodes=("5700",)),
    )
    homes = [subject(1), subject(2, postcode="8700"), subject(3, postcode="5600")]
    result = grouped(homes, REGION, regions=regions)
    assert contents(result) == {"0": [1], "1": [1, 2], "2": []}
    assert [group.value for group in result.groups] == ["Town", "All", "Empty"]


def test_a_home_whose_place_in_a_drawn_region_is_unknown_has_its_own_group():
    region = Region(name="Drawn", postcodes=("8000",), drawing=SQUARE)
    homes = [subject(1, latitude=56.05, longitude=10.05), subject(2)]
    assert contents(grouped(homes, REGION, regions=(region,))) == {"0": [1], "unknown": [2]}


def test_a_group_counts_the_homes_that_fit_beside_all_its_homes():
    homes = [subject(1, rooms=3, price=1), subject(2, rooms=3, price=9), subject(3, rooms=4, price=9)]
    limit = Limit(field="price", op=Op.AT_MOST, value=5)
    groups = grouped(homes, "rooms", ["4"], must=(limit,)).groups
    assert [(len(group.matches), group.considered) for group in groups] == [(1, 2), (0, 1)]


def test_a_number_goes_to_the_group_that_starts_with_it():
    homes = [subject(number, living_area=area) for number, area in enumerate([99, 100, 149.5, 150])]
    result = grouped(homes, "living_area", ["150", "100"])
    assert contents(result) == {"0": [0], "1": [1, 2], "2": [3]}
    assert [(group.low, group.high) for group in result.groups] == [(None, 100), (100, 150), (150, None)]


def test_unknown_and_not_applicable_are_two_groups():
    homes = [
        subject(1, plot_size=500),
        subject(2),
        subject(3, home_type=HomeType.APARTMENT, plot_size=900),
    ]
    assert contents(grouped(homes, "plot_size", ["400"])) == {
        "0": [],
        "1": [1],
        "unknown": [2],
        "not_applicable": [3],
    }


def test_a_category_and_a_yes_no_field_have_a_group_for_each_value_that_occurs():
    homes = [subject(1, energy_label="G"), subject(2, energy_label="A"), subject(3)]
    result = grouped(homes, "energy_label")
    assert [group.value for group in result.groups] == ["A", "G", None]
    garden = Field(
        "garden", unkeyed("Garden"), Kind.YES_NO, Group.HOME, lambda one: one.calculated.get("garden")
    )
    homes = [subject(number, calculated={"garden": one}) for number, one in enumerate([False, True, None])]
    result = grouped(homes, "garden", fields={**FIELDS, "garden": garden})
    assert [group.value for group in result.groups] == [True, False, None]
    assert [len(group.matches) for group in result.groups] == [1, 1, 1]


def test_a_median_needs_three_known_values_and_says_what_is_missing():
    homes = [
        subject(1, price=10, plot_size=500),
        subject(2, price=20, plot_size=600),
        subject(3, price=40),
        subject(4, home_type=HomeType.APARTMENT, price=30, plot_size=5_000),
    ]
    [group] = grouped(homes, REGION, regions=(Region(name="Town", postcodes=("8000",)),)).groups
    assert median_of(group, "price")[1:] == (25, 4, 0, 0)
    assert median_of(group, "plot_size")[1:] == (None, 2, 1, 1)
    assert median_of(group, "days_on_market")[1:] == (None, 0, 4, 0)


@pytest.mark.parametrize(
    ("numbers", "is_whole", "borders"),
    [
        (range(62, 240), False, [100, 150, 200]),
        ([1, 1, 1, 2, 2, 3], True, [2, 3]),
        ([1] * 90 + [2] * 5 + [7] * 5, True, [2]),
        ([3, 4, 4, 5, 5, 5, 6, 6, 7, 9], True, [4, 5, 6]),
        (range(1890, 2024), True, [1920, 1960, 1980]),
        ([-31, -12, -4, 0, 6, 15, 40], True, [-10, 0, 10]),
        ([5], False, []),
        ([], False, []),
    ],
)
def test_the_borders_are_round_and_split_the_homes(numbers, is_whole, borders):
    found = round_borders([Decimal(one) for one in numbers], is_whole)
    assert found == borders


def test_what_cannot_be_grouped_has_a_reason():
    assert problem_with("sauna", []) == "there is no field sauna"
    assert problem_with("energy_label", [Decimal(1)]) == "only a number has borders"
    assert problem_with("price", [Decimal(1)] * 4) == "there are more than 3 borders"
    assert problem_with(REGION, []) is None


def test_weekly_travel_has_a_median_only_when_the_search_has_trips():
    """And a home without a known time does not count in it, as for other fields."""

    def home(number, minutes):
        calculated = {**subject(number).calculated, "weekly_travel": minutes}
        return replace(subject(number), calculated=calculated, has_trips=True)

    homes = [home(1, Decimal(100)), home(2, Decimal(200)), home(3, Decimal(400)), home(4, None)]
    trip = Trip(name="Out", people=("Ea",), stops=(HOME, "work"), times_per_week=Decimal(5))
    travel = Travel(places=(StopPlace(name="work", point=(10.0, 56.0)),), trips=(trip,))
    [group] = grouped(homes, REGION, regions=(Region(name="All", postcodes=("8000",)),), travel=travel).groups
    found = median_of(group, "weekly_travel")
    assert (found.value, found.known) == (200, 3)
    [group] = grouped(homes, REGION, regions=(Region(name="All", postcodes=("8000",)),)).groups
    assert "weekly_travel" not in [median.field for median in group.medians]


def test_the_groups_of_a_travel_time_have_round_borders():
    homes = [
        replace(subject(number), calculated={"weekly_travel": Decimal(number * 37)}, has_trips=True)
        for number in range(1, 12)
    ]
    assert grouped(homes, "weekly_travel").borders == [100, 200, 300]
