import math

import pytest

from boligradar.search.drawing import MOST_CORNERS, DrawingError, crosses_itself, is_inside, repair

SQUARE = ((10.0, 56.0), (10.1, 56.0), (10.1, 56.1), (10.0, 56.1))
# The letter C, open to the east.
HOLLOW = ((10.0, 56.0), (10.3, 56.0), (10.3, 56.1), (10.1, 56.1), (10.1, 56.2), (10.3, 56.2), (10.3, 56.3),
          (10.0, 56.3))  # fmt: skip


@pytest.mark.parametrize(
    ("shape", "point", "expected"),
    [
        (SQUARE, (10.05, 56.05), True),
        (SQUARE, (10.15, 56.05), False),
        (SQUARE, (9.95, 56.05), False),
        (SQUARE, (10.05, 56.15), False),
        (HOLLOW, (10.05, 56.15), True),
        # Between the arms, so inside the box around the shape but not in the shape.
        (HOLLOW, (10.2, 56.15), False),
        (HOLLOW, (10.2, 56.25), True),
    ],
)
def test_a_point_is_inside_only_within_the_line(shape, point, expected):
    assert is_inside(shape, point) is expected
    assert is_inside(shape[::-1], point) is expected


def test_a_good_drawing_stays_as_it_is():
    assert repair(SQUARE) == SQUARE
    # A point that comes twice, and an end on the start.
    assert repair([SQUARE[0], *SQUARE, SQUARE[0]]) == SQUARE


def test_a_small_loop_at_the_end_goes_away():
    drawn = [*SQUARE, (10.0, 55.998), (9.998, 56.002), (10.004, 56.002)]
    assert crosses_itself(tuple(drawn))
    shape = repair(drawn)
    assert not crosses_itself(shape)
    assert is_inside(shape, (10.05, 56.05))
    assert set(SQUARE[1:]) <= set(shape)


def test_a_figure_of_eight_is_refused():
    with pytest.raises(DrawingError, match="crosses itself"):
        repair([(10.0, 56.0), (10.1, 56.1), (10.1, 56.0), (10.0, 56.1)])


@pytest.mark.parametrize("points", [[], SQUARE[:1], SQUARE[:2], [(10, 56), (10.0001, 56), (10, 56.0001)]])
def test_a_click_is_not_a_drawing(points):
    with pytest.raises(DrawingError, match="too small"):
        repair(points)


def test_a_drawing_has_a_limit():
    corners = MOST_CORNERS + 1
    circle = [
        (10 + math.cos(2 * math.pi * n / corners), 56 + math.sin(2 * math.pi * n / corners))
        for n in range(corners)
    ]
    assert len(repair(circle[1:])) == MOST_CORNERS
    with pytest.raises(DrawingError, match="simpler"):
        repair(circle)
