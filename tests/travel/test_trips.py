import sqlite3
from contextlib import closing
from datetime import date, datetime, time, timedelta
from decimal import Decimal

import pytest
import shapely

from boligradar.model import HOME, PlaceKind, StopPlace, Travel, TravelMode, Trip, in_english
from boligradar.travel.answers import Answers
from boligradar.travel.distance import distance_km
from boligradar.travel.places import Entry, NearPlace, Place, Places
from boligradar.travel.router import Leg, Mode
from boligradar.travel.trips import CannotPlan, Planner, Question

HOUSE = (10.0, 56.0)
AT_WORK = (10.1, 56.0)  # 6.2 km to the east
WORK = StopPlace(name="work", point=AT_WORK)
CLUB = StopPlace(name="club", point=(10.0, 56.02))  # 2.2 km to the north
AT_HOME, ON_THE_WAY, BEHIND = (9.995, 56.0), (10.05, 56.0), (9.9, 56.0)
SPEED = {Mode.BIKE: 15, Mode.CAR: 60, Mode.WALK: 5}  # km/h


def daycare(on_the_way=False, name="daycare"):
    return StopPlace(name=name, kind=PlaceKind.DAYCARE, on_the_way=on_the_way)


def trip(*stops, times=5, people=("Ea",), **changes):
    return Trip(name=" ".join(stops), stops=stops, times_per_week=times, people=people, **changes)


def entries(*points):
    return [Entry(PlaceKind.DAYCARE, f"daycare {point[0]}", shapely.Point(point)) for point in points]


def plan(travel, *points, lost=()):
    """The week with straight roads. There is no way to a point in `lost`."""
    near = {PlaceKind.DAYCARE: NearPlace(f"daycare {points[0][0]}", 1, 12, points[0]) if points else None}
    planner = Planner(travel, HOUSE, near, Places(entries(*points)))
    known: dict[Question, Leg | None] = {}
    while missing := planner.missing(known):
        for question in missing:
            km = distance_km(question.start, question.end)
            gone = question.start in lost or question.end in lost
            known[question] = None if gone else Leg(km / SPEED[question.mode] * 60, km)
    return planner.week(known)


def test_the_weekly_time_counts_each_person_and_each_time():
    alone = plan(Travel(places=(CLUB,), trips=(trip(HOME, "club"),)))
    both = plan(Travel(places=(CLUB,), trips=(trip(HOME, "club", times=2, people=("Ea", "Bo")),)))
    assert alone.minutes == pytest.approx(5 * alone.longest)
    assert both.minutes == pytest.approx(4 * alone.longest)
    assert alone.longest == pytest.approx(8.9, abs=0.1)


def test_the_bike_wins_when_the_whole_trip_is_short_enough():
    places = (CLUB, WORK)
    short = plan(Travel(places=places, trips=(trip(HOME, "club"),))).journeys[0]
    assert short.way.mode is Mode.BIKE
    # Each leg is within the limit, but the trip is not.
    there_and_back = trip(HOME, "club", HOME, bike_max_km=Decimal(3))
    long = plan(Travel(places=places, trips=(there_and_back,))).journeys[0]
    assert long.way.mode is Mode.CAR
    assert long.way.minutes == pytest.approx(4.4 + 2 * 5, abs=0.1)  # with parking after each leg


def test_a_mode_of_its_own_wins_over_the_limit():
    travel = Travel(places=(WORK,), trips=(trip(HOME, "work", mode=TravelMode.BIKE),))
    [journey] = plan(travel).journeys
    assert journey.way.km > travel.bike_max_km
    assert journey.way.mode is Mode.BIKE


def test_the_closest_place_and_the_one_on_the_way():
    trips = (trip(HOME, "daycare", "work", mode=TravelMode.BIKE),)
    closest = plan(Travel(places=(WORK, daycare()), trips=trips), BEHIND, ON_THE_WAY)
    on_the_way = plan(Travel(places=(WORK, daycare(True)), trips=trips), BEHIND, ON_THE_WAY)
    assert closest.chosen["daycare"].point == BEHIND
    assert on_the_way.chosen["daycare"].point == ON_THE_WAY
    assert on_the_way.minutes < closest.minutes


def test_all_trips_together_choose_one_place():
    """The way to work alone would choose the one near work."""
    travel = Travel(
        places=(WORK, daycare(True)),
        trips=(
            trip(HOME, "daycare", "work", times=1, mode=TravelMode.BIKE),
            trip("daycare", HOME, times=5, mode=TravelMode.BIKE),
        ),
    )
    week = plan(travel, ON_THE_WAY, AT_HOME)
    assert week.chosen["daycare"].point == AT_HOME


def test_two_places_on_the_way_are_chosen_together():
    first, second = daycare(True, "daycare"), daycare(True, "nursery")
    travel = Travel(
        places=(WORK, first, second),
        trips=(trip(HOME, "daycare", "nursery", "work", mode=TravelMode.BIKE),),
    )
    week = plan(travel, BEHIND, AT_HOME, ON_THE_WAY)
    assert week.minutes == pytest.approx(5 * distance_km(HOUSE, AT_WORK) / 15 * 60, abs=0.5)


def test_a_trip_without_a_route_makes_the_week_unknown_and_has_a_name():
    trips = (trip(HOME, "club"), trip(HOME, "work"))
    week = plan(Travel(places=(CLUB, WORK), trips=trips), lost=[AT_WORK])
    assert week.minutes is None
    assert week.longest is None
    assert in_english(week.problem) == "there is no route for home work"


def test_a_kind_without_a_place_says_so():
    travel = Travel(places=(daycare(),), trips=(trip(HOME, "daycare"),))
    with pytest.raises(CannotPlan, match="no way to daycare"):
        plan(travel)


def test_it_asks_only_for_routes_that_can_matter():
    def modes(place, known):
        travel = Travel(places=(place,), trips=(trip(HOME, place.name),))
        planner = Planner(travel, HOUSE, {}, Places([]))
        return {
            one.mode for one in planner.missing(dict.fromkeys(planner.missing({}), known) if known else {})
        }

    assert modes(CLUB, None) == {Mode.BIKE}
    assert modes(CLUB, Leg(10, 2.3)) == set()
    assert modes(CLUB, Leg(30, 7.5)) == {Mode.CAR}  # The road is much longer than the straight line.
    assert modes(WORK, None) == {Mode.CAR}


def test_another_bike_speed_needs_no_new_route_by_car():
    def missing(speed):
        travel = Travel(places=(WORK,), trips=(trip(HOME, "work"),), bike_speed=speed)
        return Planner(travel, HOUSE, {}, Places([])).missing({})

    assert missing(Decimal(25)) == missing(Decimal(18))


@pytest.mark.parametrize(
    ("trips", "why"),
    [
        ([trip(HOME, "nowhere")], "nowhere, which is not a place"),
        ([trip(HOME, "work"), trip(HOME, "work")], "two trips have the same name"),
        ([trip(HOME, HOME)], "twice in a row"),
        ([trip(HOME, "work", people=("Ea", "Ea"))], "names a person twice"),
        ([trip("a", "b"), trip("b", "c", HOME)], "a, b, c depend on each other"),
    ],
)
def test_trips_that_make_no_sense_are_refused(trips, why):
    places = (WORK, *(daycare(True, name) for name in "abc"))
    with pytest.raises(ValueError, match=why):
        Travel(places=places, trips=tuple(trips))


@pytest.mark.parametrize(
    "place",
    [
        {"name": "x"},
        {"name": "x", "point": (10, 56), "kind": "shop"},
        {"name": "x", "kind": "forest"},
        {"name": "Home", "point": (10, 56)},
    ],
)
def test_a_place_is_fixed_or_automatic(place):
    with pytest.raises(ValueError, match=r"a place has|Input should be|is taken"):
        StopPlace.model_validate(place)


def test_a_trip_has_two_stops_or_more():
    with pytest.raises(ValueError, match="at least 2"):
        trip(HOME)


def test_legs_are_kept_beside_their_network(tmp_path):
    travel = Travel(places=(WORK,), trips=(trip(HOME, "work"),))
    [question] = Planner(travel, HOUSE, {}, Places([])).missing({})
    found = {question: Leg(12.5, 6.1, True), question._replace(mode=Mode.BIKE): None}
    Answers(tmp_path / "answers.sqlite3").add_legs(found)
    assert Answers(tmp_path / "answers.sqlite3").legs == found


def school_entries(*named):
    return [Entry(PlaceKind.SCHOOL, name, shapely.Point(point)) for name, point in named]


@pytest.mark.parametrize(
    ("district", "found"),
    [
        ("Opdigtet Skole", "Opdigtet Skole"),
        ("Opdigtet Skole_Udskoling", "Opdigtet Skole"),
        ("Opdigtet", "Opdigtet Skole, afd. Nord"),
        ("Anden Skole", None),
        ("Skolen", None),
    ],
)
def test_the_school_of_a_district_is_found_by_its_name(district, found):
    places = Places(school_entries(("Opdigtet Skole", ON_THE_WAY), ("Opdigtet Skole, afd. Nord", BEHIND)))
    if found == "Opdigtet Skole, afd. Nord":
        places = Places(school_entries(("Opdigtet Skole, afd. Nord", BEHIND)))
    place = places.named(PlaceKind.SCHOOL, HOUSE, district)
    assert (place and place.name) == found


@pytest.mark.parametrize(
    "others",
    [
        ["Prøveby Privatskole"],
        ["Prøveby Friskole", "Prøveby International School"],
        ["Prøveby Skole, Nord", "Prøveby Skole, Syd"],  # Which of the two it is, we do not know.
    ],
)
def test_a_school_that_only_shares_the_name_of_the_town_is_not_the_school_of_the_district(others):
    entries = school_entries(*((name, ON_THE_WAY) for name in others))
    assert Places(entries).named(PlaceKind.SCHOOL, HOUSE, "Prøveby") is None
    places = Places([*entries, *school_entries(("Prøveby Skole", BEHIND))])
    assert places.named(PlaceKind.SCHOOL, HOUSE, "Prøveby").name == "Prøveby Skole"


def test_a_school_of_a_district_far_away_is_not_found():
    places = Places(school_entries(("Opdigtet Skole", (10.5, 56.0))))
    assert places.named(PlaceKind.SCHOOL, HOUSE, "Opdigtet Skole", within_km=15) is None


def test_the_school_of_the_district_needs_a_choice_or_the_trip_is_unknown():
    school = StopPlace(name="school", kind=PlaceKind.SCHOOL, in_district=True)
    travel = Travel(places=(school,), trips=(trip(HOME, "school"),))
    near: dict[PlaceKind, NearPlace | None] = {PlaceKind.SCHOOL: NearPlace("Nærmeste Skole", 1, 12, AT_HOME)}
    with pytest.raises(CannotPlan, match="school of the district"):
        Planner(travel, HOUSE, near, Places([]))
    chosen = Place(PlaceKind.SCHOOL, "Opdigtet Skole", ON_THE_WAY)
    planner = Planner(travel, HOUSE, near, Places([]), {"school": chosen})
    assert [question.end for question in planner.missing({})] == [ON_THE_WAY]


@pytest.mark.parametrize(
    "changes", [{"kind": PlaceKind.DAYCARE}, {"kind": PlaceKind.SCHOOL, "on_the_way": True}]
)
def test_only_a_school_can_be_that_of_the_district(changes):
    with pytest.raises(ValueError, match="that of the district"):
        StopPlace(name="school", in_district=True, **changes)


def by_transit(question):
    """A line at 20 km/h each quarter: who must arrive by 08:20 takes the one that arrives at 08:15."""
    km = distance_km(question.start, question.end)
    minutes = km / 20 * 60
    arrives = datetime.combine(date(2027, 1, 6), question.arrive_by)
    arrives -= timedelta(minutes=arrives.minute % 15)
    return Leg(minutes, km, leaves=(arrives - timedelta(minutes=minutes)).time())


def plan_transit(travel):
    planner = Planner(travel, HOUSE, {}, Places([]), timetables=True)
    known: dict[Question, Leg | None] = {}
    asked = []
    while missing := planner.missing(known):
        for question in missing:
            asked.append(question)
            known[question] = by_transit(question)
    return planner.week(known), asked


def test_by_public_transport_each_leg_arrives_when_the_next_one_leaves_and_the_wait_counts():
    club = StopPlace(name="club", point=ON_THE_WAY)  # 3.1 km, and then 3.1 km to work
    travel = Travel(
        places=(club, WORK),
        trips=(trip(HOME, "club", "work", mode=TravelMode.TRANSIT, arrive_by=time(8, 20)),),
    )
    week, asked = plan_transit(travel)
    [journey] = week.journeys
    # The last line arrives at 08:15. The first must arrive when the last leaves, so it takes an earlier one.
    assert asked[0].arrive_by == time(8, 20)
    assert asked[1].arrive_by == by_transit(asked[0]).leaves
    assert journey.way.mode is Mode.TRANSIT
    assert journey.way.leaves == by_transit(asked[1]).leaves
    ride = distance_km(HOUSE, ON_THE_WAY) / 20 * 60 + distance_km(ON_THE_WAY, AT_WORK) / 20 * 60
    assert journey.way.minutes > ride  # with the wait for the second line
    assert journey.way.minutes == pytest.approx(
        (
            datetime.combine(date(2027, 1, 6), time(8, 15))
            - datetime.combine(date(2027, 1, 6), journey.way.leaves)
        ).total_seconds()
        / 60
    )


def test_a_trip_by_public_transport_without_a_route_is_unknown():
    travel = Travel(places=(WORK,), trips=(trip(HOME, "work", mode=TravelMode.TRANSIT),))
    planner = Planner(travel, HOUSE, {}, Places([]), timetables=True)
    [question] = planner.missing({})
    assert question.arrive_by == time(8)
    assert planner.week({question: None}).minutes is None


def test_legs_by_public_transport_are_kept_with_their_time(tmp_path):
    travel = Travel(places=(WORK,), trips=(trip(HOME, "work", mode=TravelMode.TRANSIT),))
    [question] = Planner(travel, HOUSE, {}, Places([]), timetables=True).missing({})
    found = {question: Leg(30.5, 7.0, leaves=time(7, 29), walk_only=True)}
    Answers(tmp_path / "answers.sqlite3").add_legs(found)
    assert Answers(tmp_path / "answers.sqlite3").legs == found


def test_legs_from_before_public_transport_are_calculated_again(tmp_path):
    file = tmp_path / "answers.sqlite3"
    with closing(sqlite3.connect(file)) as db, db:
        db.execute(
            "CREATE TABLE legs (start_longitude REAL, start_latitude REAL, end_longitude REAL, "
            "end_latitude REAL, "
            "mode TEXT, bike_speed REAL, minutes REAL, km REAL, ferry INTEGER)"
        )
        db.execute("INSERT INTO legs VALUES (10, 56, 10.1, 56, 'car', 0, 9, 6.5, 0)")
    assert Answers(file).legs == {}


def test_public_transport_without_timetables_cannot_be_planned():
    travel = Travel(places=(WORK,), trips=(trip(HOME, "work", mode=TravelMode.TRANSIT),))
    with pytest.raises(CannotPlan, match="timetables"):
        Planner(travel, HOUSE, {}, Places([]))
