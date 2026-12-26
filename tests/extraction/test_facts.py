import json

import pytest
from pydantic import ValidationError

from boligradar.extraction.facts import (
    Fact,
    HomeExtraction,
    check_quotes,
    closest_quotes,
    quote_exists,
    retry_prompt,
)

# Invented listing text.
LISTING = """Villa fra 1934 i god stand. Taget er udskiftet i 2023, og køkkenet er fra 2019.
Til huset hører en integreret garage med plads til 2 biler – og en åben carport i indkørslen.
Der er fire gode soveværelser."""

UNKNOWN = {"value": None, "quote": None, "source": None, "confidence": "low"}


def fact(value, quote):
    return {"value": value, "quote": quote, "source": "listing", "confidence": "high"}


def extraction(**changes):
    data = {
        "condition": fact("maintained", "i god stand"),
        "attachment": UNKNOWN,
        "bedrooms": fact(4, "fire gode soveværelser"),
        "kitchen_year": fact(2019, "køkkenet er fra 2019"),
        "bathroom_year": UNKNOWN,
        "roof_year": fact(2023, "Taget er udskiftet i 2023"),
        "has_covered_parking": fact(True, "en integreret garage"),
        "covered_parking": [
            {
                "enclosure": fact("closed", "integreret garage"),
                "cars": fact(2, "plads til 2 biler"),
                "placement": fact("integrated", "integreret garage"),
                "ev_charger": UNKNOWN,
            },
            {
                "enclosure": fact("open", "åben carport"),
                "cars": UNKNOWN,
                "placement": UNKNOWN,
                "ev_charger": UNKNOWN,
            },
        ],
        "red_flags": [],
        "questions_for_agent": ["Hvor gammelt er badeværelset?"],
    }
    return HomeExtraction.model_validate(data | changes)


def test_real_quotes_pass():
    assert check_quotes(extraction(), {"listing": LISTING}) == []


def test_harmless_differences_are_accepted():
    assert quote_exists("TAGET  er\nudskiftet", LISTING)
    assert quote_exists("2 biler - og en åben", LISTING)


def test_number_must_match_whole_word():
    assert not quote_exists("2 biler", "plads til 12 biler")


def test_invented_quote_is_rejected_with_closest_real_text():
    bad = extraction(roof_year=fact(2023, "Taget blev udskiftet i 2023"))
    [r] = check_quotes(bad, {"listing": LISTING})
    assert r.path == "roof_year"
    assert "Taget er udskiftet i 2023" in r.closest[0].text
    assert all(c.text in LISTING for c in r.closest)
    assert r.closest[0].text in retry_prompt([r])


def test_nested_fact_has_usable_path():
    data = extraction().model_dump()
    data["covered_parking"][0]["cars"]["quote"] = "plads til tre biler"
    [r] = check_quotes(HomeExtraction.model_validate(data), {"listing": LISTING})
    assert r.path == "covered_parking.0.cars"


def test_missing_source_is_rejected():
    assert len(check_quotes(extraction(), {})) == 9


def test_closest_quotes_handles_short_and_empty_text():
    assert closest_quotes("en lang sætning med mange ord", "kort") != []
    assert closest_quotes("noget", "") == []


@pytest.mark.parametrize(
    "data",
    [
        {"value": 2, "quote": None, "source": "listing", "confidence": "high"},
        {"value": None, "quote": "tekst", "source": "listing", "confidence": "low"},
        {"value": 2, "quote": None, "source": "photo", "confidence": "low"},
    ],
)
def test_value_and_evidence_must_agree(data):
    with pytest.raises(ValidationError):
        Fact[int].model_validate(data)


def test_json_schema_can_be_exported():
    json.dumps(HomeExtraction.model_json_schema())


def test_no_covered_parking_excludes_a_garage():
    with pytest.raises(ValidationError, match="cannot list a garage"):
        extraction(has_covered_parking=fact(False, "en integreret garage"))


def test_no_covered_parking_is_fine_without_a_garage():
    assert extraction(has_covered_parking=fact(False, "en integreret garage"), covered_parking=[])
