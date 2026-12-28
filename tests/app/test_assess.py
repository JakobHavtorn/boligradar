"""Checks that a calculated field names exactly the facts without which it is unknown."""

from decimal import Decimal

import pytest
from tests.buildings import buildings
from tests.homes import TODAY, subject

from boligradar.app.assess import assess
from boligradar.app.settings import Settings
from boligradar.model import Budget, Heating, Valuation
from boligradar.search.fields import FIELDS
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
    assert value(key, facts) is not None
    lost = {name for name in facts if value(key, {**facts, name: None}) is None}
    assert lost == set(FIELDS[key].needs)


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
