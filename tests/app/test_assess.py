"""Checks that a calculated field names exactly the facts without which it is unknown."""

from decimal import Decimal

import pytest
from tests.buildings import buildings
from tests.homes import TODAY, subject

from boligradar.app.judging.assess import assess, costs_of
from boligradar.app.judging.travel_desk import Journeys
from boligradar.app.storage.settings import Settings
from boligradar.model import Budget, Heating, HomeType, LoanChoice, LoanType, PlaceKind, Valuation, in_english
from boligradar.search.fields import FIELDS, NOT_APPLICABLE
from boligradar.search.market import Market

FACTS = {"price": 3_000_000, "owner_cost": 2_500, "living_area": 120}
PLACE = {"latitude": 56.0, "longitude": 10.0}
OTHERS = [subject(number, **FACTS, **PLACE).home for number in range(2, 9)]


def value(key, facts):
    listed = {name: fact for name, fact in facts.items() if name != "heating"}
    home = subject(registers={"buildings": buildings(heating=facts["heating"])}, **listed, **PLACE).home
    return FIELDS[key].read(assess(home, Budget(), Settings(), TODAY, market=Market(OTHERS)))


@pytest.mark.parametrize("key", [key for key, field in FIELDS.items() if field.needs])
def test_a_calculated_field_names_what_it_needs(key):
    facts = {**FACTS, "heating": Heating.DISTRICT}
    if FIELDS[key].read(subject()) is NOT_APPLICABLE:
        pytest.skip("not for a house")
    assert value(key, facts) is not None
    lost = {name for name in facts if value(key, {**facts, name: None}) is None}
    assert lost == {name for name in FIELDS[key].needs if FIELDS[name].read(subject()) is not NOT_APPLICABLE}


def test_the_owner_cost_is_what_a_listing_states_and_else_an_estimate():
    valuation = Valuation(
        year=2024,
        property_value=Decimal(3_000_000),
        land_value=Decimal(1_000_000),
        is_from_old_system=False,
        is_indexed=False,
        has_own_land=True,
        land_tax_rate=Decimal(10),
        tax_year=2026,
    )
    field = FIELDS["owner_cost"]
    for stated in (2_500, None):
        home = subject(registers={"valuation": valuation}, **{**FACTS, "owner_cost": stated}).home
        one = assess(home, Budget(), Settings(), TODAY)
        assert (field.read(one) == 2_500, field.is_filled_by_estimate(one)) == (bool(stated), not stated)
        assert field.read(one) is not None


@pytest.mark.parametrize("home_type", HomeType)
def test_a_home_of_every_type_has_its_costs(home_type):
    """The known part always holds the loan and what the listing states."""
    home = subject(home_type=home_type, plot_size=800, **{**FACTS, "technical_price": 3_500_000}).home
    one = assess(home, Budget(), Settings(), TODAY)
    total = FIELDS["monthly_cost"].read(one)
    assert one.at_least["monthly_cost"] > 2_500
    assert total is None or total == one.at_least["monthly_cost"]
    per_m2 = {"price_per_m2": 25_000, "plot_price_per_m2": NOT_APPLICABLE}
    if home_type is HomeType.COOPERATIVE_HOME:
        per_m2["price_per_m2"] = 29_167  # by the technical price
    if home_type is HomeType.PLOT:
        per_m2 = {"price_per_m2": NOT_APPLICABLE, "plot_price_per_m2": 3_750}
    assert {key: FIELDS[key].read(one) for key in per_m2} == per_m2


@pytest.mark.parametrize("use", [True, False, None])
def test_a_plot_without_a_known_use_says_why_its_price_is_not_compared(use):
    home = subject(home_type=HomeType.PLOT, price=500_000, plot_size=800, is_for_all_year=use).home
    reasons = assess(home, Budget(), Settings(), TODAY).reasons
    assert ("price_vs_postcode" in reasons, "price_vs_similar" in reasons) == (use is None, use is None)


@pytest.mark.parametrize(
    ("home_type", "counts_heating", "reason"),
    [
        (HomeType.PLOT, True, "the plot has no house yet"),
        (HomeType.PLOT, False, "the plot has no house yet"),
        (HomeType.HOLIDAY_HOME, True, "heating: it depends on how much you use the home"),
        (HomeType.HOLIDAY_HOME, False, None),
        (HomeType.HOUSE, True, None),
    ],
)
def test_a_total_that_we_can_never_know_says_why(home_type, counts_heating, reason):
    home = subject(home_type=home_type, **FACTS).home
    one = assess(home, Budget(counts_heating=counts_heating), Settings(), TODAY)
    found = one.reasons.get("monthly_cost")
    if reason is None:
        assert found is None
    else:
        assert found is not None
        assert in_english(found) == reason


def test_roads_from_before_the_lakes_ask_for_new_ones_and_never_say_that_there_is_no_lake():
    found = assess(
        subject(**PLACE).home, Budget(), Settings(), TODAY, journeys=Journeys({PlaceKind.SHOP: None}, None)
    )
    assert in_english(found.reasons["shop_distance"]) == "we found no way to one"
    assert "Get them again" in in_english(found.reasons["lake_distance"])


def test_the_payment_of_the_interest_only_years_counts_for_the_limits():
    home = subject(**FACTS, **PLACE).home
    plain = costs_of(home, Budget(), Settings(), TODAY)
    loan = LoanChoice(type=LoanType.F5, interest_only_years=10)
    interest_only = costs_of(home, Budget(loan=loan), Settings(), TODAY)
    assert interest_only.financing
    assert plain.financing
    assert interest_only.financing.payment_after
    assert interest_only.payment_changes_in == TODAY.year + 10
    assert plain.payment_changes_in is None
    # The heating of this home is unknown, so the known part of the month is what we compare.
    lower = plain.financing.payment - interest_only.financing.payment
    assert lower > 0
    assert plain.monthly.known - interest_only.monthly.known == pytest.approx(lower)
