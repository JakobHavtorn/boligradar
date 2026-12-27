from decimal import Decimal

import pytest
from pydantic import ValidationError

from boligradar.model import HomeType
from boligradar.search.fields import FIELDS
from boligradar.search.search import Search, problems

FULL = {
    "name": "Example",
    "regions": [{"name": "East", "postcodes": ["8000"], "municipalities": ["615"]}],
    "home_types": ["house"],
    "must": [
        {"field": "price", "op": "<=", "value": 5000000, "if_unknown": "exclude"},
        {"field": "rooms", "op": ">=", "value": 1},
        {"field": "energy_label", "op": "in", "value": ["A", "B"]},
    ],
    "wishes": [
        {"field": "living_area", "ideal": 180, "worst": 110, "weight": 5},
        {"field": "plot_size", "good": [600, 1000.5], "zero": [100, 3000]},
        {"field": "energy_label", "op": "in", "value": ["A"]},
    ],
    "group_weights": {"home": 5, "costs": 1},
    "sort": {"field": "price", "descending": True},
}


def test_a_search_survives_export_and_import():
    search = Search.model_validate(FULL)
    assert problems(search, FIELDS) == []
    assert search.must[1].value == Decimal(1)
    assert Search.model_validate_json(search.model_dump_json()) == search


@pytest.mark.parametrize("older", [{}, {"home_types": []}])
def test_a_search_from_before_apartments_does_not_get_them(older):
    """An empty list meant all types then, and these two were all."""
    types = Search.model_validate({"name": "A"} | older).home_types
    assert types == {HomeType.HOUSE, HomeType.TERRACED_HOUSE}


@pytest.mark.parametrize(
    ("must", "problem"),
    [
        ({"field": "sauna", "op": "="}, "no field sauna"),
        ({"field": "price", "op": "in"}, "does not support in"),
        ({"field": "price", "op": "<=", "value": ["A"]}, "Price cannot be"),
        ({"field": "price", "op": "<=", "value": True}, "Price cannot be"),
        ({"field": "energy_label", "op": "in", "value": ["Z"]}, "Energy label cannot be"),
    ],
)
def test_a_limit_must_fit_its_field(must, problem):
    [found] = problems(Search(name="X", must=[must]), FIELDS)
    assert problem in found


@pytest.mark.parametrize(
    "wish",
    [
        {"field": "sauna"},
        {"field": "price", "value": ["A"]},
        {"field": "energy_label", "ideal": 1, "worst": 2},
        {"field": "energy_label", "value": ["Z"], "op": "in"},
    ],
)
def test_a_wish_must_fit_its_field(wish):
    assert len(problems(Search(name="X", wishes=[wish]), FIELDS)) == 1


def test_a_municipality_must_exist():
    search = Search(name="X", regions=[{"name": "A", "municipalities": ["999"]}])
    assert "999" in problems(search, FIELDS)[0]


@pytest.mark.parametrize(
    "changes",
    [
        {"name": ""},
        {"regions": [{"name": "A", "postcodes": ["80"]}]},
        {"regions": [{"name": "A"}, {"name": "a"}]},
        {"unexpected": 1},
    ],
)
def test_a_broken_search_is_refused(changes):
    with pytest.raises(ValidationError):
        Search.model_validate({"name": "X"} | changes)
