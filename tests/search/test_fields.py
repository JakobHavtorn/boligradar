from dataclasses import replace
from decimal import Decimal

import pytest
from tests.buildings import buildings
from tests.homes import carport, garage, subject

from boligradar.facts import FACTS
from boligradar.model import (
    Heating,
    HomeType,
    ListingFields,
    Nature,
    NatureArea,
    NatureType,
    Noise,
    NoiseLevel,
)
from boligradar.search.fields import FIELDS, NOT_APPLICABLE


@pytest.mark.parametrize(
    ("parking", "garages", "carports", "together"),
    [
        (None, None, None, None),
        ((garage(20), garage(15), carport(18)), Decimal(35), Decimal(18), Decimal(53)),
        ((garage(20),), Decimal(20), None, Decimal(20)),
        ((carport(33),), None, Decimal(33), Decimal(33)),
        ((garage(20), garage()), None, None, None),
    ],
)
def test_a_garage_or_carport_counts_with_its_total_area(parking, garages, carports, together):
    home = subject(covered_parking=parking)
    assert FIELDS["garage_area"].read(home) == garages
    assert FIELDS["carport_area"].read(home) == carports
    assert FIELDS["covered_parking_area"].read(home) == together


# The fields of a cooperative home or a plot only.
_PLOT = {"plot_size", "lake_on_plot", "stream_on_plot", "nature_share"}
_OTHER_TYPES = {"technical_price", "plot_price_per_m2", "is_for_all_year"}


@pytest.mark.parametrize(
    ("home", "fields"),
    [
        ({"home_type": HomeType.APARTMENT}, {"floors", "basement_area"} | _PLOT | _OTHER_TYPES),
        ({"home_type": HomeType.HOUSE}, {"floor", "has_lift", "association_fee"} | _OTHER_TYPES),
        ({"home_type": HomeType.HOLIDAY_HOME}, {"floor", "has_lift", "association_fee"} | _OTHER_TYPES),
        (
            {"home_type": HomeType.COOPERATIVE_HOME},
            {"floors", "basement_area", "association_fee"} | _PLOT | (_OTHER_TYPES - {"technical_price"}),
        ),
        (
            {"home_type": HomeType.TERRACED_HOUSE, "is_plot_shared": True},
            {"floor", "has_lift", "association_fee"} | _PLOT | _OTHER_TYPES,
        ),
    ],
)
def test_a_field_that_does_not_apply_is_neither_known_nor_unknown(home, fields):
    """Sources state the plot and the floors of the whole building for an apartment."""
    one = replace(subject(**home, plot_size=900, floors=5), has_trips=True)
    stated = {key: field for key, field in FIELDS.items() if key not in FACTS or field.stated}
    assert {key for key, field in stated.items() if field.read(one) is NOT_APPLICABLE} == fields


def test_a_plot_has_no_fact_of_a_building():
    plot = subject(home_type=HomeType.PLOT, plot_size=900, living_area=100, build_year=1950, rooms=4)
    known = {key for key, field in FIELDS.items() if field.stated and field.read(plot) is not NOT_APPLICABLE}
    assert known == {
        "price",
        "owner_cost",
        "plot_size",
        "is_for_all_year",
    }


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
    quiet = NoiseLevel(day=None, night=None, nearby=None)
    road = NoiseLevel(day=day, night=None, nearby=day)
    noise = Noise(road=road, all_roads_mapped=all_roads_mapped, rail=quiet, airport=quiet)
    assert FIELDS["road_noise"].read(subject(registers={"noise": noise})) == value


def test_nature_is_unknown_until_the_register_found_the_plot():
    none = Nature(areas=(), share=Decimal(0), has_stream=False, types_nearby=(), has_stream_nearby=False)
    area = NatureArea(type=NatureType.LAKE, on_plot=Decimal(300))
    lake = none.model_copy(
        update={"areas": (area,), "share": Decimal(30), "types_nearby": (NatureType.LAKE,)}
    )
    near_stream = none.model_copy(update={"has_stream_nearby": True})

    def read(nature, home_type=HomeType.HOUSE):
        home = subject(home_type=home_type, registers={"nature": nature})
        return [
            FIELDS[key].read(home)
            for key in ("lake_on_plot", "stream_on_plot", "nature_share", "nature_nearby")
        ]

    assert FIELDS["nature_nearby"].read(subject()) is None
    assert read(None) == [None, None, None, None]
    assert read(none) == [False, False, 0, False]
    assert read(near_stream) == [False, False, 0, True]
    assert read(lake) == [True, False, 30, True]
    # The homes of a building share the plot, but what lies near it is near each of them.
    assert read(lake, HomeType.APARTMENT) == [NOT_APPLICABLE, NOT_APPLICABLE, NOT_APPLICABLE, True]
