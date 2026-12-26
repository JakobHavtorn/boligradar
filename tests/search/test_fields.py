from decimal import Decimal

import pytest
from tests.homes import carport, garage, subject

from boligradar.model import ListingFields
from boligradar.search.fields import FIELDS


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


def test_the_facts_behind_a_field_are_listing_fields():
    for field in FIELDS.values():
        assert set(field.facts) <= set(ListingFields.model_fields)
        assert field.facts or not field.stated
