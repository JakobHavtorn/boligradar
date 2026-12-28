import pytest

from boligradar.registers.shapes import distance_to, point_of, polygon_text, polygons_of, simplified

SQUARE = [(0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0), (0.0, 0.0)]


def test_reads_points_and_areas():
    assert point_of("POINT (724434.93 6175755.61)") == (724434.93, 6175755.61)
    assert point_of("POINT Z (1 2 3)") == (1, 2)
    with_hole = "((0 0, 9 0, 9 9, 0 0), (1 1, 2 1, 2 2, 1 1))"
    assert [len(rings) for rings in polygons_of(f"POLYGON {with_hole}")] == [2]
    islands = polygons_of(f"MULTIPOLYGON ({with_hole}, ((20 20, 21 20, 21 21, 20 20)))")
    assert [len(rings) for rings in islands] == [2, 1]
    assert islands[1][0][0] == (20, 20)


@pytest.mark.parametrize("text", ["", "POINT EMPTY", "LINESTRING (0 0, 1 1)", "MULTIPOLYGON EMPTY"])
def test_another_shape_is_a_fault(text):
    with pytest.raises(ValueError, match="not a"):
        point_of(text)
    with pytest.raises(ValueError, match="not an area"):
        polygons_of(text)


def test_writes_what_it_reads():
    assert polygons_of(polygon_text([SQUARE])) == [[SQUARE]]


def test_leaves_out_points_that_change_little():
    detailed = [SQUARE[0], (50.0, 3.0), *SQUARE[1:3], (50.0, 130.0), *SQUARE[3:]]
    assert simplified(detailed, 10) == [*SQUARE[:3], (50.0, 130.0), *SQUARE[3:]]
    assert simplified(SQUARE, 500) == []


def test_the_distance_to_an_area_is_zero_inside_it_and_not_in_its_hole():
    hole = [(40.0, 40.0), (60.0, 40.0), (60.0, 60.0), (40.0, 60.0), (40.0, 40.0)]
    area = [[SQUARE, hole]]
    assert distance_to((10, 10), area) == 0
    assert distance_to((50, 55), area) == 5
    assert distance_to((130, 140), area) == 50
    assert distance_to((130, 140), [*area, [[(x + 120, y + 145) for x, y in SQUARE]]]) == 5
