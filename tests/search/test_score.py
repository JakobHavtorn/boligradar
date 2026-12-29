from decimal import Decimal

import pytest
from pydantic import ValidationError
from tests.homes import ids, subject

from boligradar.model import HomeType
from boligradar.search.evaluate import evaluate, score_of
from boligradar.search.fields import Group
from boligradar.search.score import fulfilment
from boligradar.search.search import Op, Search, Sort, Wish

AREA = Wish(field="living_area", ideal=180, worst=100, weight=3)
PLOT = Wish(field="plot_size", good=(600, 1000), weight=1)
PRICE = Wish(field="price", ideal=2_000_000, worst=4_000_000)
YEAR = Wish(field="build_year", ideal=2020, worst=1920)


def search(*wishes, **changes):
    return Search(name="Test", wishes=wishes, **changes)


@pytest.mark.parametrize(
    ("wish", "value", "expected"),
    [
        (AREA, 100, 0),
        (AREA, 140, 0.5),
        (AREA, 180, 1),
        (AREA, 90, 0),
        (AREA, 500, 1),
        (PRICE, 2_000_000, 1),
        (PRICE, 3_000_000, 0.5),
        (PRICE, 5_000_000, 0),
        (PLOT, 600, 1),
        (PLOT, 1000, 1),
        (PLOT, 450, 0.5),
        (PLOT, 300, 0),
        (PLOT, 1500, 0.5),
        (PLOT, 2000, 0),
        (Wish(field="plot_size", good=(600, 1000), zero=(500, 1100)), 550, 0.5),
        (Wish(field="plot_size", good=(600, 1000), zero=(500, 1100)), 1100, 0),
        (Wish(field="rooms", ideal=4, worst=4), 4, 1),
        (Wish(field="rooms", ideal=4, worst=4), 5, 0),
    ],
)
def test_number_wishes(wish, value, expected):
    assert fulfilment(wish, Decimal(value)) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("wish", "value", "expected"),
    [
        (Wish(field="x", value=True), True, 1),
        (Wish(field="x", value=True), False, 0),
        (Wish(field="energy_label", op=Op.IN, value=("A", "B")), "B", 1),
        (Wish(field="energy_label", op=Op.IN, value=("A", "B")), "C", 0),
        (Wish(field="energy_label", op=Op.NOT_IN, value=("G",)), "C", 1),
        (Wish(field="energy_label", op=Op.IN, value=("A",), partly={"B": 60}), "A", 1),
        (Wish(field="energy_label", op=Op.IN, value=("A",), partly={"B": 60}), "B", 0.6),
        (Wish(field="energy_label", op=Op.IN, value=("A",), partly={"B": 60}), "C", 0),
        (Wish(field="energy_label", op=Op.IN, value=(), partly={"B": 60}), "B", 0.6),
    ],
)
def test_yes_no_and_category_wishes(wish, value, expected):
    assert fulfilment(wish, value) == expected


def shares(one, **home):
    return [part.share for part in score_of(one, subject(**home)).parts]


@pytest.mark.parametrize(
    "one",
    [
        search(AREA),
        search(AREA, PLOT, PRICE, YEAR),
        search(AREA, PLOT, PRICE, YEAR, group_weights={"costs": 5, "home": 1}),
        search(AREA, PLOT, Wish(field="price"), group_weights={"location": 5}),
    ],
)
def test_the_shares_add_up_to_one(one):
    assert sum(shares(one)) == pytest.approx(1)


def test_groups_and_wishes_have_their_own_weights():
    one = search(AREA, PLOT, PRICE, group_weights={"home": 1, "costs": 3})
    assert shares(one) == pytest.approx([0.25 * 3 / 4, 0.25 * 1 / 4, 0.75])


def test_an_unknown_wish_counts_as_nothing_but_shows_what_is_possible():
    one = search(AREA, PRICE)
    score = score_of(one, subject(1, living_area=140))
    assert score.value == pytest.approx(0.25)
    assert score.best == pytest.approx(0.75)
    assert [part.group for part in score.parts] == [Group.HOME, Group.COSTS]


def test_a_wish_that_does_not_apply_leaves_its_points_to_the_others():
    one = search(AREA, PLOT, PRICE, group_weights={"home": 1, "costs": 3})
    apartment = {"home_type": HomeType.APARTMENT, "living_area": 180, "price": 2_000_000}
    assert shares(one, **apartment) == pytest.approx([0.25, 0.75])
    score = score_of(one, subject(**apartment, plot_size=5_000))
    assert (score.value, score.best) == (pytest.approx(1), pytest.approx(1))
    # A house whose plot is unknown can still gain those points.
    unknown_plot = score_of(one, subject(living_area=180, price=2_000_000))
    assert unknown_plot.value < unknown_plot.best


def test_a_group_whose_wishes_do_not_apply_has_no_part_of_the_score():
    one = search(PLOT, PRICE, group_weights={"home": 5, "costs": 1})
    assert shares(one, home_type=HomeType.APARTMENT) == pytest.approx([1])
    assert score_of(search(PLOT), subject(home_type=HomeType.APARTMENT)) is None


def test_little_knowledge_never_beats_a_known_good_home():
    one = search(AREA, PRICE)
    known, unknown = subject(1, living_area=170, price=2_200_000), subject(2, living_area=180)
    assert ids(
        evaluate(search(AREA, PRICE, sort=Sort(field="score", descending=True)), [unknown, known])
    ) == [1, 2]
    assert score_of(one, unknown).best > score_of(one, known).value


def test_a_home_without_any_known_wish_has_no_score_and_is_last():
    homes = [subject(1), subject(2, living_area=100), subject(3, living_area=150)]
    for field in ("score", "best_score"):
        result = evaluate(search(AREA, PRICE, sort=Sort(field=field, descending=True)), homes)
        assert ids(result) == [3, 2, 1]
        assert result.matches[-1].score.value is None


def test_the_best_score_can_order_differently():
    homes = [subject(1, living_area=140, price=3_000_000), subject(2, living_area=130)]
    assert ids(evaluate(search(AREA, PRICE, sort=Sort(field="score", descending=True)), homes)) == [1, 2]
    assert ids(evaluate(search(AREA, PRICE, sort=Sort(field="best_score", descending=True)), homes)) == [2, 1]


def test_a_search_without_wishes_has_no_scores_and_sorts_by_price():
    homes = [subject(1, price=9), subject(2, price=1)]
    result = evaluate(search(sort=Sort(field="score", descending=True)), homes)
    assert ids(result) == [2, 1]
    assert result.matches[0].score is None


def test_a_wish_field_gets_a_chart_before_the_user_fills_it_in():
    result = evaluate(search(Wish(field="rooms")), [subject(1, rooms=3)])
    assert sum(result.distributions["rooms"].counts) == 1
    assert result.matches[0].score is None


@pytest.mark.parametrize(
    "form",
    [
        {"ideal": 1},
        {"ideal": 1, "worst": 2, "good": (1, 2)},
        {"good": (2, 1)},
        {"zero": (1, 2)},
        {"good": (1, 4), "zero": (2, 5)},
        {"weight": 0},
    ],
)
def test_a_wish_has_exactly_one_form(form):
    with pytest.raises(ValidationError):
        Wish(field="rooms", **form)


@pytest.mark.parametrize(("percent", "points"), [(-40, 0), (-30, 0.5), (-20, 1), (0, 1), (10, 0.5), (20, 0)])
def test_a_good_range_below_zero_falls_over_its_own_width(percent, points):
    wish = Wish(field="price_vs_similar", good=(-20, 0))
    assert fulfilment(wish, Decimal(percent)) == pytest.approx(points)
