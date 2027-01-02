from dataclasses import replace
from decimal import Decimal

import pytest
from tests.buildings import buildings
from tests.homes import carport, garage, subject

from boligradar.facts import own_fact
from boligradar.model import (
    Heating,
    HomeType,
    ListingFields,
    Nature,
    NatureType,
    Noise,
    NoiseLevel,
    OpenWater,
    OpenWaters,
    OpenWaterType,
    TextKey,
    in_english,
)
from boligradar.search.fields import FIELDS, NOT_APPLICABLE, fields_with, help_parts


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
    stated = {key: field for key, field in FIELDS.items() if not field.is_only_from_model}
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

    def read(nature, home_type=HomeType.HOUSE):
        home = subject(home_type=home_type, registers={"nature": nature})
        return FIELDS["nature_share"].read(home), FIELDS["nature_nearby"].read(home)

    assert FIELDS["nature_nearby"].read(subject()) is None
    assert FIELDS["nature_share"].read(subject()) is None
    assert read(None) == (None, None)
    assert read(none) == (0, False)
    assert read(none.model_copy(update={"has_stream_nearby": True})) == (0, True)
    bog = none.model_copy(update={"share": Decimal(30), "types_nearby": (NatureType.BOG,)})
    assert read(bog) == (30, True)
    # The homes of a building share the plot, but what lies near it is near each of them.
    assert read(bog, HomeType.APARTMENT) == (NOT_APPLICABLE, True)


def test_a_lake_and_a_stream_on_the_plot_and_near_it():
    def read(waters, home_type=HomeType.HOUSE):
        home = subject(home_type=home_type, registers={"open_water": waters})
        keys = ("lake_on_plot", "lake_nearby", "stream_on_plot", "stream_nearby")
        return [FIELDS[key].read(home) for key in keys]

    def water(type_, distance):
        return OpenWater(type=type_, distance=Decimal(distance), on_plot=Decimal(0), is_protected=False)

    assert FIELDS["lake_nearby"].read(subject()) is None
    assert read(None) == [None] * 4
    assert read(OpenWaters(waters=())) == [False] * 4
    some = OpenWaters(waters=(water(OpenWaterType.LAKE, 0), water(OpenWaterType.STREAM, 60)))
    assert read(some) == [True, True, False, True]
    assert read(some, HomeType.APARTMENT) == [NOT_APPLICABLE, True, NOT_APPLICABLE, True]


def test_every_field_has_help_that_says_what_it_measures():
    own = own_fact("Cargo bike", "Is there room for a cargo bike?")
    for field in fields_with([own]).values():
        assert field.help.key is not TextKey.EMPTY, field.key
        assert in_english(field.help), field.key


def test_the_help_of_an_own_question_holds_the_question():
    own = own_fact("Cargo bike", "Is there room for a cargo bike?")
    assert in_english(fields_with([own])[own.key].help) == (
        "Your own question: Is there room for a cargo bike?"
    )


@pytest.mark.parametrize(
    ("key", "source"),
    [
        ("price", "The listing states it."),
        ("has_lift", "The listing states it."),
        ("price_per_m2", "Boligradar calculates it."),
        ("days_on_market", "Boligradar calculates it."),
        ("heating", "From the building register (BBR)."),
        ("road_noise", "From the noise map."),
        ("nature_share", "From the register of protected nature (§ 3)."),
        ("lake_nearby", "From the map of lakes and streams."),
        ("condition", "A model reads this in the text of the listing, so it can be wrong."),
        ("daylight", "A model sees this in the photos of the listing. That is less certain than a text."),
    ],
)
def test_the_help_of_a_field_names_its_source(key, source):
    assert in_english(help_parts(FIELDS[key])[1]) == source


def test_the_help_of_an_estimate_says_so():
    assert [in_english(part) for part in help_parts(FIELDS["monthly_cost"])[1:]] == [
        "Boligradar calculates it.",
        "It is an estimate.",
    ]
    assert len(help_parts(FIELDS["price"])) == 2
