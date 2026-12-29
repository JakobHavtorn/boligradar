from decimal import Decimal

import pytest

from boligradar.extraction.numbers import unknown_numbers, values_in


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("It costs 16.450 kr.", 16_450.4),
        ("It costs 16,450 kr.", 16_450.4),
        ("It costs 16 450 kr.", 16_450),
        ("It is about 20,000 kr. a month", 19_843),
        ("omkring 20.000 kr.", 19_843),
        ("The price is 2.5 million", 2_495_000),
        ("Prisen er 2,5 mio. kr.", 2_495_000),
        ("It has 142 m2 to live in", 142),
        ("The label says 12.5%", 12.5),
        ("It costs kr.16.450", 16_450),
        ("It costs DKK 16,450 with label D and route E45", 16_450),
        ("From 3.250.000,50 kr.", 3_250_000.5),
        ("Built in 1965.", 1965),
        ("The road is -7% shorter", -7),
    ],
)
def test_a_number_can_be_rounded_and_written_in_two_ways(text, value):
    assert unknown_numbers(text, values_in({"value": value})) == []


@pytest.mark.parametrize(
    ("text", "value", "wrong"),
    [
        ("It costs 16,540 kr.", 16_450, ["16,540"]),
        ("about 20,000 kr.", 24_000, ["about 20,000"]),
        ("2.5 million", 2_700_000, ["2.5 million"]),
        ("20,000 kr.", 19_843, ["20,000"]),  # It does not say that it is rounded.
        ("3 million", 2_600_000, ["3 million"]),
        ("5 km away", 4.6, ["5"]),
        ("It has 4 rooms and 2 baths", 4, ["2"]),
        ("It costs kr.99.999", 5, ["99.999"]),
        ("It costs DKK99,999", 5, ["99,999"]),
        ("It costs EUR99999 or 99999kr", 5, ["99999", "99999"]),
        ("It costs almost twenty thousand kr.", 20_000, ["twenty thousand"]),
        ("Det koster tyve tusind kr.", 20_000, ["tyve tusind"]),
    ],
)
def test_another_number_is_unknown(text, value, wrong):
    assert unknown_numbers(text, values_in(value)) == wrong


def test_values_come_from_all_depths_and_from_dates():
    data = {"a": [{"b": 1.5}, True, None, "sold 2004-11-23 for 2.100.000 kr."], "Area (12 m)": -3}
    found = set(values_in(data))
    assert {Decimal("1.5"), Decimal(2004), Decimal(11), Decimal(23), Decimal(2_100_000)} <= found
    assert {Decimal(12), Decimal(3)} <= found
