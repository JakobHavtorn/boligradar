"""How the facts of the reading, the fields and the user become one answer."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from tests.homes import garage, subject

from boligradar.app.home_page.house_view import ParkingView, stated_values
from boligradar.model import (
    Correction,
    CoveredParking,
    Evidence,
    FoundFact,
    HomeFacts,
    HomeReading,
    HomeType,
    OpenWater,
    OpenWaters,
    OpenWaterType,
    ParkingKind,
    ReadParking,
    in_english,
)
from boligradar.search.fields import FIELDS

AT = datetime(2026, 1, 1, tzinfo=UTC)


def found(value, quote="citat"):
    return FoundFact(value=value, confidence="high", evidence=(Evidence(text="text:source 1", quote=quote),))


def reads(one, parking=(), corrections=None, conflicts=(), **facts):
    """The home of `one`, with these facts as one reading of its texts and photos found them."""
    reading = HomeReading(
        at=AT,
        model="small",
        fingerprint="invented",
        found=HomeFacts(
            facts={key: found(value) for key, value in facts.items()},
            parking=tuple(ReadParking(kind=found(kind)) for kind in parking),
            conflicts=conflicts,
            unverified=("view",),
            questions=(),
        ),
        texts={"text:source 1": "citat"},
        sources={"text:source 1": "source 1"},
    )
    changes = {
        "reading": reading,
        "corrections": {key: Correction(value=value, at=AT) for key, value in (corrections or {}).items()},
    }
    return type(one)(home=one.home.model_copy(update=changes), today=one.today)


@pytest.mark.parametrize(
    ("listing", "text", "user", "value", "from_model"),
    [
        (True, False, None, True, False),
        (None, False, None, False, True),
        (True, False, False, False, False),
        (None, None, None, None, False),
    ],
)
def test_the_user_counts_before_a_listing_and_a_listing_before_its_reading(
    listing, text, user, value, from_model
):
    home = subject(home_type=HomeType.APARTMENT, has_lift=listing)
    facts = {} if text is None else {"has_lift": text}
    home = reads(home, corrections={} if user is None else {"has_lift": user}, **facts)
    field = FIELDS["has_lift"]
    assert (field.read(home), field.is_from_model(home)) == (value, from_model)
    assert not field.is_filled_by_estimate(home)


def test_an_unknown_fact_says_why():
    assert in_english(subject().home.why_no_fact("view")) == "no text and no photo to read"
    home = reads(subject(), corrections={"bedrooms": None}).home
    assert in_english(home.why_no_fact("view")) == "the model gave no real quote"
    assert in_english(home.why_no_fact("roof_year")) == "not in the texts or the photos"
    assert in_english(home.why_no_fact("bedrooms")) == "you rejected what the model read"


def test_a_fact_of_a_photo_names_the_photo_that_shows_it():
    reading = HomeReading(
        at=AT,
        model="small",
        fingerprint="invented",
        found=HomeFacts(
            facts={
                "kitchen_state": FoundFact(
                    value="Good",
                    confidence="medium",
                    evidence=(Evidence(photo=1),),
                )
            },
            parking=(),
        ),
        photos=("https://photos.example/kitchen",),
        photo_source="source 1",
    )
    home = subject().home.model_copy(update={"reading": reading})
    fact = home.facts["kitchen_state"]
    assert (fact.value, fact.source, fact.photo) == ("Good", "source 1", "https://photos.example/kitchen")
    assert FIELDS["kitchen_state"].is_from_model(type("Subject", (), {"home": home})())


def views(stated, read, **more):
    home = reads(subject(covered_parking=stated), parking=read, **more).home
    return [(one.kind.value, one.area, one.is_stated, len(one.facts)) for one in ParkingView.all_of(home)]


def test_a_garage_of_the_fields_and_one_of_the_reading_are_the_same():
    carport = CoveredParking(kind=ParkingKind.CARPORT)
    assert views((garage(20), carport), ["open", "closed"]) == [
        ("garage", 20.0, True, 1),
        ("carport", None, True, 1),
    ]


def test_two_garages_and_one_in_the_reading_stay_apart():
    assert views((garage(20), garage(15)), ["closed"]) == [
        ("garage", 20.0, True, 0),
        ("garage", 15.0, True, 0),
        ("garage", None, False, 1),
    ]


def test_no_garage_is_only_known_when_a_source_says_so():
    field = FIELDS["has_covered_parking"]
    assert field.read(subject()) is None
    assert field.read(reads(subject(), has_covered_parking=False)) is False
    assert field.read(subject(covered_parking=(garage(20),))) is True
    assert views(None, ["closed"], corrections={"has_covered_parking": False}) == []


def with_water(on_map, text=None, user="nothing"):
    """`on_map` is None before the map has answered."""
    lake = OpenWater(type=OpenWaterType.LAKE, distance=Decimal(0), on_plot=Decimal(200), is_protected=False)
    registers = {} if on_map is None else {"open_water": OpenWaters(waters=(lake,) if on_map else ())}
    facts = {} if text is None else {"lake_on_plot": text}
    return reads(
        subject(registers=registers),
        corrections={} if user == "nothing" else {"lake_on_plot": user},
        **facts,
    )


@pytest.mark.parametrize(
    ("home", "value", "from_model"),
    [
        (with_water(on_map=None), None, False),
        (with_water(on_map=False), False, False),
        (with_water(on_map=False, text=True), True, True),
        (with_water(on_map=None, text=True), True, True),
        (with_water(on_map=True, text=True), True, False),
        (with_water(on_map=True, text=False), True, False),
        (with_water(on_map=False, text=False), False, False),
        (with_water(on_map=True, user=False), False, False),
        (with_water(on_map=False, text=True, user=None), False, False),
        (with_water(on_map=False, user=True), True, False),
    ],
)
def test_a_text_adds_a_pond_that_the_map_lacks(home, value, from_model):
    field = FIELDS["lake_on_plot"]
    assert (field.read(home), field.is_from_model(home)) == (value, from_model)
    # What lies near the plot comes from the map alone.
    assert FIELDS["lake_nearby"].read(home) == field.registered(home)


def test_the_page_names_who_states_a_pond():
    def says(home):
        stated = stated_values(home, {}).get("lake_on_plot", [])
        return [(one.source, one.value, one.model_found_it_in) for one in stated]

    on_map, not_on_map = ("GeoDanmark", True, None), ("GeoDanmark", False, None)
    assert says(with_water(on_map=True)) == [on_map]
    assert says(with_water(on_map=False, text=True)) == [
        ("source 1", True, "text"),
        not_on_map,
    ]
    assert says(with_water(on_map=True, text=False)) == [
        on_map,
        ("source 1", False, "text"),
    ]
    assert says(with_water(on_map=False, user=True)) == [(None, True, "text"), not_on_map]
