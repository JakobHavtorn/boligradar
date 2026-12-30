import pytest
import shapely
from tests.travel.invented_roads import EAST, ISLAND, NORTH, SEA, WEST, square, write_roads

from boligradar.model import PlaceKind
from boligradar.travel.answers import Answers
from boligradar.travel.nearest import MOST_TRIES, nearest
from boligradar.travel.places import Entry, Places, add_daycares, load_places, read_places, save_places
from boligradar.travel.router import Leg, ValhallaRouter


def shop(name, point):
    return Entry(PlaceKind.SHOP, name, shapely.Point(point))


class Roads:
    """Each way is as long as the test says, and otherwise a straight kilometre for each 0.01 degrees."""

    def __init__(self, ways, ferries=()):
        self.ways, self.ferries = ways, ferries
        self.asked = []

    def line(self, start, end, mode, bike_speed, leaves=None):
        raise NotImplementedError

    def legs(self, pairs, mode, bike_speed, arrive_by=None):
        ends = [end for _, end in pairs]
        self.asked += ends
        return [(km := self.ways[end]) and Leg(km * 12, km, end in self.ferries) for end in ends]


HOME = (10.0, 56.0)  # Here, 0.01 degrees of longitude are 624 m.
NEAR, MIDDLE, FAR, FARTHEST = ((10.0 + step / 100, 56.0) for step in (1, 2, 4, 8))


def hunt(ways, ferries=()):
    places = Places([shop(f"shop {place[0]}", place) for place in ways])
    roads = Roads(ways, ferries)
    return nearest([HOME], places, roads)[0][PlaceKind.SHOP], roads.asked


def test_the_nearest_by_the_way_wins_and_it_stops_when_no_other_can_be_nearer():
    best, asked = hunt({NEAR: 4.0, MIDDLE: 1.5, FAR: 2.5, FARTHEST: 5.0})
    assert best.point == MIDDLE
    assert (best.km, best.minutes) == (1.5, 18.0)
    assert asked == [NEAR, MIDDLE]


def test_a_place_without_a_way_is_passed_over():
    best, asked = hunt({NEAR: None, MIDDLE: None, FAR: 3.0, FARTHEST: 6.0})
    assert best.point == FAR
    assert asked == [NEAR, MIDDLE, FAR]


def test_a_place_across_the_water_counts_only_when_there_is_no_other():
    ways = {NEAR: 1.0, MIDDLE: 2.0, FAR: 5.0}
    best, _ = hunt(ways, ferries=[NEAR, MIDDLE])
    assert (best.point, best.ferry) == (FAR, False)
    best, _ = hunt(ways, ferries=ways)
    assert (best.point, best.ferry) == (NEAR, True)


def test_it_gives_up_after_many_places():
    best, asked = hunt({(10.0 + step / 1000, 56.0): None for step in range(60)})
    assert best is None
    assert len(asked) == MOST_TRIES


def test_the_distance_to_an_area_ends_at_its_edge():
    park = shapely.box(10.01, 55.99, 10.02, 56.01)
    places = Places([Entry(PlaceKind.PARK, "Prøveparken", park)])
    inside, outside = (found[PlaceKind.PARK] for found in nearest([(10.015, 56.0), HOME], places, Roads({})))
    assert inside.km == 0
    assert (outside.name, round(outside.km, 2), outside.minutes) == ("Prøveparken", 0.62, None)
    assert inside.point is None
    assert outside.point == pytest.approx((10.01, 56.0), abs=0.0001)
    assert PlaceKind.COAST not in nearest([HOME], places, Roads({}))[0]


def test_the_places_come_from_the_map(tmp_path):
    file = tmp_path / "town.osm.pbf"
    write_roads(
        file,
        {
            WEST: {"shop": "supermarket", "name": "Prøvekøb"},
            EAST: {"amenity": "school", "name": "Prøveskolen"},
            NORTH: {"amenity": "school", "name": "Prøve Gymnasium"},
            ISLAND: {"amenity": "childcare"},
            SEA: {"railway": "station", "name": "Prøvested"},
        },
        [
            (square(WEST, 0.005), {"landuse": "forest", "name": "Prøveskoven"}),
            (square(NORTH, 0.0005), {"natural": "wood", "name": "Three trees"}),
            (square(EAST, 0.0005), {"leisure": "park", "name": "Prøveparken"}),
            (square(ISLAND, 0.02), {"natural": "coastline"}),
            (square(SEA, 0.002), {"natural": "water", "name": "Prøvesøen"}),
            (square(SEA, 0.0002), {"natural": "water", "water": "pond", "name": "Three ducks"}),
            (square(SEA, 0.003), {"natural": "water", "water": "canal", "name": "Prøvekanalen"}),
            (square(ISLAND, 0.02), {"natural": "water", "name": "Prøvehavnen"}),
        ],
    )
    found = [(one.kind, one.name) for one in read_places(file)]
    assert sorted(found) == [
        ("coast", ""),
        ("daycare", ""),
        ("forest", "Prøveskoven"),
        ("lake", "Prøvesøen"),
        ("park", "Prøveparken"),
        ("school", "Prøveskolen"),
        ("shop", "Prøvekøb"),
        ("station", "Prøvested"),
    ]


def test_a_building_for_daycare_counts_when_the_map_has_none_near_it():
    """A hundred metres are about 0.0016 degrees of longitude here."""
    known = Entry(PlaceKind.DAYCARE, "Prøvehuset", shapely.box(10.0, 56.0, 10.001, 56.001))
    school = Entry(PlaceKind.SCHOOL, "Prøveskolen", shapely.Point(10.1, 56.0))
    beside, second_building = (10.002, 56.0), (10.1005, 56.0)
    found = add_daycares([known, school], [beside, (10.1, 56.0), second_building, (10.2, 56.0)])
    assert found[:2] == [known, school]
    assert [(one.kind, one.name, one.outline.x) for one in found[2:]] == [
        ("daycare", "", 10.1),
        ("daycare", "", 10.2),
    ]
    assert add_daycares([school], []) == [school]


def test_it_works_with_the_real_route_planner(network, tmp_path):
    save_places(tmp_path / "places.sqlite3", [shop("Prøvekøb", NORTH), shop("On the island", ISLAND)])
    places = load_places(tmp_path / "places.sqlite3")
    west, island, sea = nearest([WEST, ISLAND, SEA], places, ValhallaRouter(network.tiles))
    assert west[PlaceKind.SHOP].name == "Prøvekøb"
    assert round(west[PlaceKind.SHOP].km, 1) == 3.0
    assert island[PlaceKind.SHOP].name == "On the island"
    assert sea[PlaceKind.SHOP] is None


def test_answers_are_kept_beside_their_network(tmp_path):
    [found] = nearest([HOME], Places([shop("Prøvekøb", NEAR)]), Roads({NEAR: 1.2}, ferries=[NEAR]))
    Answers(tmp_path / "answers.sqlite3").add_nearest({HOME: found})
    kept = Answers(tmp_path / "answers.sqlite3")
    assert kept.nearest(HOME) == found
    assert kept.nearest(NEAR) is None
