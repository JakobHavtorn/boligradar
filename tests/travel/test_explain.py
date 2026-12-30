from itertools import pairwise

import pytest
import shapely

from boligradar.model import HOME, PlaceKind, StopPlace, Travel, Trip
from boligradar.travel.distance import distance_km
from boligradar.travel.explain import Explainer
from boligradar.travel.nearest import Nearest
from boligradar.travel.places import Entry, NearPlace, Place, Places
from boligradar.travel.router import Leg, Mode

HOUSE = (10.0, 56.0)
WORK = StopPlace(name="work", point=(10.05, 56.0))  # 3.1 km to the east
BEHIND, ON_THE_WAY, FAR, LOST = (9.995, 56.0), (10.02, 56.0), (9.95, 56.0), (10.0, 56.001)


class StraightRoads:
    """Nobody can reach LOST."""

    def legs(self, pairs, mode, bike_speed, arrive_by=None):
        speed = {Mode.BIKE: bike_speed, Mode.CAR: 60, Mode.WALK: 5}[mode]
        return [
            None if LOST in pair else Leg(distance_km(*pair) / speed * 60, distance_km(*pair))
            for pair in pairs
        ]

    def line(self, start, end, mode, bike_speed, leaves=None):
        return [start, end]


def daycare(point):
    return Place(PlaceKind.DAYCARE, str(point), point)


def explain(on_the_way=False, choice=None, work=WORK, roads=None):
    places = Places(
        Entry(PlaceKind.DAYCARE, str(point), shapely.Point(point))
        for point in (BEHIND, ON_THE_WAY, FAR, LOST)
    )
    travel = Travel(
        places=(work, StopPlace(name="daycare", kind=PlaceKind.DAYCARE, on_the_way=on_the_way)),
        trips=(Trip(name="Out", people=("Ea",), stops=(HOME, "daycare", "work"), times_per_week=5),),
    )
    near: Nearest = {PlaceKind.DAYCARE: NearPlace(str(BEHIND), 0.3, 4, BEHIND)}
    return Explainer(travel, HOUSE, near, places, roads or StraightRoads(), {}).explain(choice or {})


def km(*points):
    return sum(distance_km(start, end) for start, end in pairwise(points))


def test_a_trip_shows_the_time_with_the_other_mode():
    [short] = explain().trips
    assert (short.journey.way.mode, short.other.mode) == (Mode.BIKE, Mode.CAR)
    [far] = explain(work=StopPlace(name="work", point=(10.12, 56.0))).trips
    assert (far.journey.way.mode, far.other.mode) == (Mode.CAR, Mode.BIKE)


def test_a_fault_leaves_out_only_the_other_mode_or_the_option():
    class Faulty(StraightRoads):
        def legs(self, pairs, mode, bike_speed, arrive_by=None):
            pairs = list(pairs)
            if mode is Mode.CAR or (mode is Mode.BIKE and any(FAR in pair for pair in pairs)):
                raise RuntimeError("broken")
            return super().legs(pairs, mode, bike_speed)

    found = explain(roads=Faulty())
    [trip] = found.trips
    assert (trip.journey.way.mode, trip.other) == (Mode.BIKE, None)
    assert [option.place.point for option in found.options["daycare"]] == [ON_THE_WAY]


def test_the_next_options_come_with_what_they_change():
    found = explain()
    assert found.chosen["daycare"].point == BEHIND
    options = found.options["daycare"]
    # By their distance on foot, without the one that nobody can reach.
    assert [option.place.point for option in options] == [ON_THE_WAY, FAR]
    longer = km(HOUSE, BEHIND, WORK.point) - km(HOUSE, ON_THE_WAY, WORK.point)
    assert options[0].difference == pytest.approx(-5 * longer / 18 * 60, abs=0.1)


def test_the_options_on_the_way_come_in_the_order_of_their_time():
    found = explain(on_the_way=True)
    assert found.chosen["daycare"].point == ON_THE_WAY
    options = found.options["daycare"]
    assert [option.place.point for option in options] == [BEHIND, FAR]
    assert 0 < options[0].difference < options[1].difference


def test_the_choice_of_the_user_wins_and_the_others_stay_options():
    found = explain(on_the_way=True, choice={"daycare": daycare(FAR)})
    assert found.chosen["daycare"].point == FAR
    assert [option.place.point for option in found.options["daycare"]] == [ON_THE_WAY, BEHIND]
    assert found.options["daycare"][0].difference < 0


def test_a_choice_of_another_kind_does_not_count():
    """The user changed the place in the search from a shop to a daycare."""
    found = explain(choice={"daycare": Place(PlaceKind.SHOP, "Shop", FAR)})
    assert found.chosen["daycare"].point == BEHIND
