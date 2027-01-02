from dataclasses import replace

from tests.homes import subject

from boligradar.app.judging.unknown import reasons_of
from boligradar.model import HomeType, in_english
from boligradar.search.fields import FIELDS, is_known


def on_an_index_page(**fields):
    """A home of which we know only what a list of homes says."""
    one = subject(**fields)
    listings = tuple(listing.model_copy(update={"is_read": False}) for listing in one.home.listings)
    return replace(one, home=one.home.model_copy(update={"listings": listings}))


def test_each_unknown_value_has_a_reason_and_no_other_value_has_one():
    one = subject(home_type=HomeType.APARTMENT, price=3_000_000)
    unknown = {
        key for key, field in FIELDS.items() if field.applies_to(one) and not is_known(field.read(one))
    }
    assert set(reasons_of(one, FIELDS)) == unknown


def test_a_page_that_we_have_not_read_can_still_state_the_value():
    assert in_english(reasons_of(on_an_index_page(), FIELDS)["build_year"]) == "not read yet"
    assert in_english(reasons_of(subject(), FIELDS)["build_year"]) == "not found"
    assert in_english(reasons_of(subject(), FIELDS)["own_rating"]) == "not rated"


def test_a_register_that_has_not_answered_is_not_one_without_the_value():
    assert in_english(reasons_of(subject(), FIELDS)["road_noise"]) == "not checked yet"
    assert in_english(reasons_of(subject(), FIELDS)["heating"]) == "not checked yet"
