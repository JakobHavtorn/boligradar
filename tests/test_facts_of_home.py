"""How the facts of the texts, the fields and the user become one answer."""

from datetime import UTC, datetime

import pytest
from tests.homes import garage, subject

from boligradar.app.house_view import ParkingView
from boligradar.model import (
    Correction,
    CoveredParking,
    HomeType,
    ListingReading,
    ParkingKind,
    Quoted,
    ReadParking,
    TextFacts,
)
from boligradar.search.fields import FIELDS

AT = datetime(2026, 1, 1, tzinfo=UTC)


def quoted(value):
    return Quoted(value=value, quote="citat", confidence="high")


def reads(one, parking=(), corrections=None, **facts):
    """The home of `one`, with these facts in the text of its listing."""
    found = TextFacts(
        facts={key: quoted(value) for key, value in facts.items()},
        parking=tuple(ReadParking(kind=quoted(kind)) for kind in parking),
        unverified=("view",),
        questions=(),
    )
    [listing] = one.home.listings
    listing = listing.model_copy(update={"reading": ListingReading(at=AT, found=found)})
    changes = {
        "listings": (listing,),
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
def test_the_user_counts_before_a_listing_and_a_listing_before_its_text(
    listing, text, user, value, from_model
):
    home = subject(home_type=HomeType.APARTMENT, has_lift=listing)
    facts = {} if text is None else {"has_lift": text}
    home = reads(home, corrections={} if user is None else {"has_lift": user}, **facts)
    field = FIELDS["has_lift"]
    assert (field.read(home), field.is_from_model(home)) == (value, from_model)
    assert not field.is_filled_by_estimate(home)


def test_an_unknown_fact_says_why():
    assert subject().home.why_no_fact("view") == "no text to read"
    home = reads(subject(), corrections={"bedrooms": None}).home
    assert home.why_no_fact("view") == "the model gave no real quote"
    assert home.why_no_fact("roof_year") == "not in the text"
    assert home.why_no_fact("bedrooms") == "you rejected what the model read"


def views(stated, read, **more):
    home = reads(subject(covered_parking=stated), parking=read, **more).home
    return [(one.kind.value, one.area, one.is_stated, len(one.facts)) for one in ParkingView.all_of(home)]


def test_a_garage_of_the_fields_and_one_of_the_text_are_the_same():
    carport = CoveredParking(kind=ParkingKind.CARPORT)
    assert views((garage(20), carport), ["open", "closed"]) == [
        ("garage", 20.0, True, 1),
        ("carport", None, True, 1),
    ]


def test_two_garages_and_one_in_the_text_stay_apart():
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
