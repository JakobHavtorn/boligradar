"""Checks that a calculated field names exactly the facts without which it is unknown."""

import pytest
from tests.buildings import buildings
from tests.homes import TODAY, subject

from boligradar.app.assess import assess
from boligradar.app.settings import Settings
from boligradar.model import Budget, Heating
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
