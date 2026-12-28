from dataclasses import replace
from decimal import Decimal

import pytest
from tests.buildings import buildings
from tests.homes import carport, garage, subject

from boligradar.facts import FACTS
from boligradar.model import Heating, HomeType, ListingFields, Noise, NoiseLevel
from boligradar.search.fields import FIELDS, NOT_APPLICABLE


@pytest.mark.parametrize(
    ("parking", "garages", "carports"),
    [
        (None, None, None),
        ((garage(20), garage(15), carport(18)), Decimal(35), Decimal(18)),
        ((garage(20),), Decimal(20), None),
        ((garage(20), garage()), None, None),
    ],
)
def test_a_garage_or_carport_counts_with_its_total_area(parking, garages, carports):
    home = subject(covered_parking=parking)
    assert FIELDS["garage_area"].read(home) == garages
    assert FIELDS["carport_area"].read(home) == carports


@pytest.mark.parametrize(
    ("home", "fields"),
    [
        ({"home_type": HomeType.APARTMENT}, {"plot_size", "floors", "basement_area"}),
        ({"home_type": HomeType.HOUSE}, {"floor", "has_lift", "association_fee"}),
        (
            {"home_type": HomeType.TERRACED_HOUSE, "is_plot_shared": True},
            {"plot_size", "floor", "has_lift", "association_fee"},
        ),
    ],
)
def test_a_field_that_does_not_apply_is_neither_known_nor_unknown(home, fields):
    """Sources state the plot and the floors of the whole building for an apartment."""
    one = replace(subject(**home, plot_size=900, floors=5), has_trips=True)
    stated = {key: field for key, field in FIELDS.items() if key not in FACTS or field.stated}
    assert {key for key, field in stated.items() if field.read(one) is NOT_APPLICABLE} == fields


def test_a_lift_is_yes_or_no_or_unknown():
    answers = [
        FIELDS["has_lift"].read(subject(home_type=HomeType.APARTMENT, has_lift=one))
        for one in (True, False, None)
    ]
    assert answers == [True, False, None]


def test_the_facts_behind_a_field_are_listing_fields():
    for field in FIELDS.values():
        assert set(field.facts) <= set(ListingFields.model_fields)
        assert field.facts or not field.stated


def test_facts_that_only_the_building_register_has_are_unknown_until_it_has_answered():
    keys = ("heating", "roof", "basement_area")
    found = buildings(heating=Heating.HEAT_PUMP, basement=60)
    known, unchecked = subject(registers={"buildings": found}), subject()
    assert [FIELDS[key].read(known) for key in keys] == ["Heat pump", None, 60]
    assert [FIELDS[key].read(unchecked) for key in keys] == [None, None, None]


@pytest.mark.parametrize(
    ("day", "all_roads_mapped", "value"),
    [(65, True, 65), (65, False, 65), (None, True, 50), (None, False, None)],
)
def test_road_noise_is_unknown_and_not_low_where_the_map_lacks_roads(day, all_roads_mapped, value):
    quiet = NoiseLevel(day=None, night=None)
    road = NoiseLevel(day=day, night=None)
    noise = Noise(road=road, all_roads_mapped=all_roads_mapped, rail=quiet, airport=quiet)
    assert FIELDS["road_noise"].read(subject(registers={"noise": noise})) == value
