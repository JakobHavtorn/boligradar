from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from itertools import pairwise

import pytest
from tests.travel.invented_roads import EAST, HARBOUR, ISLAND, NORTH, SEA, WEST
from tests.travel.invented_timetables import END, START, at

from boligradar.travel.distance import distance_km
from boligradar.travel.router import Mode, ValhallaRouter, read_line

BIKE = 18
ROAD_MODES = [Mode.BIKE, Mode.CAR, Mode.WALK]  # public transport needs a time


@pytest.fixture(scope="module")
def router(network):
    return ValhallaRouter(network.tiles)


def test_a_route_follows_the_roads(router):
    [leg] = router.legs([(WEST, NORTH)], Mode.BIKE, BIKE)
    assert leg.km == pytest.approx(3.0, abs=0.05)
    assert distance_km(WEST, NORTH) < 2.3
    assert 8 < leg.minutes < 14
    assert not leg.ferry


def test_each_mode_has_its_own_pace(router):
    walk, bike, car = (
        router.legs([(WEST, EAST)], mode, BIKE)[0].minutes for mode in (Mode.WALK, Mode.BIKE, Mode.CAR)
    )
    assert walk > bike > car
    assert router.legs([(WEST, EAST)], Mode.BIKE, 12)[0].minutes > bike


@pytest.mark.parametrize("mode", ROAD_MODES)
def test_a_pair_without_a_route_is_none_and_the_others_keep_theirs(router, mode):
    legs = router.legs([(WEST, EAST), (WEST, ISLAND), (SEA, EAST), (EAST, NORTH)], mode, BIKE)
    assert [leg is None for leg in legs] == [False, True, True, False]


@pytest.mark.parametrize("mode", ROAD_MODES)
def test_a_place_far_from_every_road_has_no_route(router, mode):
    """Valhalla would move it to the nearest road, and not count the way to it."""
    longitude, latitude = WEST
    near, far = (longitude, latitude + 0.005), (longitude, latitude + 0.1)  # 0.6 km and 11 km
    found, *none = router.legs([(near, EAST), (far, EAST), (EAST, far)], mode, BIKE)
    assert found is not None
    assert none == [None, None]


def test_a_route_with_a_ferry_says_so(router):
    [leg] = router.legs([(ISLAND, HARBOUR)], Mode.CAR, BIKE)
    assert leg.ferry


def test_nothing_to_ask(router):
    assert router.legs([], Mode.CAR, BIKE) == []


def test_several_threads_can_ask_at_the_same_time(router):
    """The same planner in two threads stops the whole program, and this test with it."""

    def ask(_):
        return router.legs([(WEST, NORTH), (NORTH, WEST)] * 5, Mode.BIKE, BIKE)

    with ThreadPoolExecutor(8) as pool:
        assert len({str(answer) for answer in pool.map(ask, range(40))}) == 1


def test_a_line_goes_along_the_route(router):
    line = router.line(WEST, NORTH, Mode.BIKE, BIKE)
    [leg] = router.legs([(WEST, NORTH)], Mode.BIKE, BIKE)
    assert distance_km(line[0], WEST) < 0.05
    assert distance_km(line[-1], NORTH) < 0.05
    assert sum(distance_km(start, end) for start, end in pairwise(line)) == pytest.approx(leg.km, abs=0.05)
    assert router.line(WEST, ISLAND, Mode.WALK, BIKE) == []


def test_a_line_as_text():
    """The example from the documentation of the format, with 6 decimals instead of 5."""
    assert read_line("_p~iF~ps|U_ulLnnqC_mqNvxq`@") == [(-12.02, 3.85), (-12.095, 4.07), (-12.6453, 4.3252)]


@pytest.fixture(scope="module")
def transit(transit_network):
    return ValhallaRouter(transit_network.tiles, transit_network.info.timetables.weekday)


def test_public_transport_leaves_as_late_as_it_can_and_still_arrives_in_time(transit):
    # 0.5 km on foot to the stop, the bus of 08:10 to 08:16, and 0.5 km on foot.
    [leg] = transit.legs([(START, END)], Mode.TRANSIT, BIKE, time(8, 30))
    assert leg.leaves.strftime("%H:%M") == "08:04"
    assert 17 < leg.minutes < 19  # 6 minutes on foot, the bus of 6 minutes, and 6 on foot, without a wait
    assert not leg.walk_only
    [later] = transit.legs([(START, END)], Mode.TRANSIT, BIKE, time(8, 55))
    assert later.leaves.strftime("%H:%M") == "08:34"  # the bus of 08:40


def test_public_transport_is_a_walk_when_no_line_is_faster(transit):
    [leg] = transit.legs([(START, at(1.2))], Mode.TRANSIT, BIKE, time(8, 30))
    assert leg.walk_only
    [walk] = transit.legs([(START, at(1.2))], Mode.WALK, BIKE)
    assert leg.minutes == pytest.approx(walk.minutes)
    assert leg.leaves.strftime("%H:%M") == (
        datetime(2027, 1, 6, 8, 30) - timedelta(minutes=walk.minutes)
    ).strftime("%H:%M")


def test_public_transport_before_the_first_bus_is_a_walk(transit):
    [leg] = transit.legs([(START, END)], Mode.TRANSIT, BIKE, time(7, 0))
    assert leg.walk_only
    assert leg.minutes > 55


def test_public_transport_needs_timetables(router):
    with pytest.raises(ValueError, match="timetables"):
        router.legs([(WEST, EAST)], Mode.TRANSIT, BIKE, time(8))
