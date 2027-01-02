import threading
import time
from decimal import Decimal

import pytest
import shapely
from tests.homes import subject

from boligradar.app.demo.demo import InventedRoads, InventedRouter
from boligradar.app.judging.travel_desk import (
    FAILED,
    NO_NETWORK,
    NO_POSITION,
    WAITS,
    TravelDesk,
    with_district,
)
from boligradar.app.storage.home_store import HomeStore
from boligradar.model import (
    HOME,
    ListingFields,
    PlaceKind,
    SchoolDistrict,
    SchoolDistricts,
    Sentence,
    StopPlace,
    Travel,
    Trip,
)
from boligradar.travel.answers import Answers
from boligradar.travel.places import Entry, Place, Places

AARHUS = {"latitude": 56.15, "longitude": 10.2}


def home(number=1, **fields):
    return subject(number, **fields).home


def near(desk, homes):
    return {number: found.near for number, found in desk.look(homes, Travel()).items()}


def test_it_calculates_in_the_background_and_then_has_the_answer():
    desk = TravelDesk(InventedRoads())
    homes = [home(1, **AARHUS), home(2)]
    assert near(desk, homes) == {1: WAITS, 2: NO_POSITION}
    desk.wait(10)
    assert desk.progress is None
    found = near(desk, homes)[1]
    assert not isinstance(found, str)
    assert found[PlaceKind.SHOP].km > 0
    assert desk.by_bike(homes[0], found, Travel())[PlaceKind.SHOP] < found[PlaceKind.SHOP].minutes


class Roads(InventedRoads):
    def __init__(self, router=None):
        super().__init__()
        network = super().network()
        self.opened = router and network._replace(router=router)

    def network(self):
        return self.opened


def test_without_a_network_nothing_waits():
    desk = TravelDesk(Roads())
    assert near(desk, [home(1, **AARHUS)]) == {1: NO_NETWORK}
    assert desk.progress is None


def test_a_search_without_trips_needs_no_network(client, save, monkeypatch):
    monkeypatch.setattr(InventedRoads, "network", lambda self: None)
    save(1, fields=ListingFields(price=Decimal(3_000_000), **AARHUS))
    save(2, fields=ListingFields(price=Decimal(5_000_000)))
    search = {
        "name": "Test",
        "must": [{"field": "price", "op": "<=", "value": 4_000_000}],
        "wishes": [{"field": "price", "ideal": 2_000_000, "worst": 4_000_000}],
    }
    client.post("/api/searches", json=search)
    found = client.post("/api/evaluate?search_id=1", json=search).json()
    [row] = found["rows"]
    assert (row["street"], row["score"]["points"], found["calculates"]) == ("Prøvevej 1", 50, None)
    assert row["reasons"]["shop_distance"] == NO_NETWORK.model_dump(mode="json")
    page = client.get(f"/api/searches/1/homes/{row['id']}").json()
    assert (page["near"], page["travel"], page["is_calculating"]) == ([], None, False)


def test_a_fault_is_not_tried_again_and_does_not_spoil_the_others():
    class Faulty(InventedRouter):
        def legs(self, pairs, *how):
            if any(start == (9.0, 56.0) for start, _ in pairs):
                raise RuntimeError("broken")
            return super().legs(pairs, *how)

    desk = TravelDesk(Roads(Faulty()))
    homes = [home(1, **AARHUS), home(2, latitude=56.0, longitude=9.0), home(3, latitude=56.1, longitude=10)]
    near(desk, homes)
    desk.wait(10)
    found = near(desk, homes)
    assert found[2] == FAILED
    assert not isinstance(found[1], str)
    assert not isinstance(found[3], str)
    assert desk.progress is None


def test_a_new_network_calculates_again():
    roads = InventedRoads()
    desk, place = TravelDesk(roads), home(1, **AARHUS)
    near(desk, [place])
    desk.wait(10)
    roads._network = roads.network()._replace(answers=Answers(None))
    assert near(desk, [place]) == {1: WAITS}
    desk.wait(10)
    assert near(desk, [place]) != {1: WAITS}


def test_a_late_fault_of_an_old_network_does_not_count_for_the_new_one():
    asked, replaced = threading.Event(), threading.Event()

    class Replaced(InventedRouter):
        def legs(self, pairs, *how):
            asked.set()
            replaced.wait(10)
            raise RuntimeError("the files are gone")

    roads = Roads(Replaced())
    desk, place = TravelDesk(roads), home(1, **AARHUS)
    near(desk, [place])
    asked.wait(10)
    roads.opened = InventedRoads().network()
    assert near(desk, [place]) == {1: WAITS}
    replaced.set()
    desk.wait(10)
    assert near(desk, [place]) != {1: FAILED}
    desk.wait(10)
    assert not isinstance(near(desk, [place])[1], str)


def test_an_answer_that_comes_after_the_look_asks_for_another_look():
    """The rows then say "being calculated", although nothing waits any more."""
    desk = TravelDesk(InventedRoads())
    before = desk.answered
    assert desk.look([home(1, **AARHUS)], Travel())[1].near == WAITS
    desk.wait(10)
    assert desk.progress is None
    assert desk.progress_since(before) == (1, 1)
    assert desk.progress_since(desk.answered) is None


def test_a_search_can_have_a_limit_on_a_distance(client, database, save):
    save(1, fields=ListingFields(price=Decimal(3_000_000), **AARHUS))
    search = {"name": "Test", "must": [{"field": "shop_distance", "op": "<=", "value": 50}]}
    first = client.post("/api/evaluate", json=search).json()
    assert first["limits"] == [{"ruled_out": 0, "unknown": 1}]
    assert first["rows"][0]["reasons"]["shop_distance"] == WAITS.model_dump(mode="json")
    while client.post("/api/evaluate", json=search).json()["calculates"]:
        time.sleep(0.01)
    row = client.post("/api/evaluate", json=search).json()["rows"][0]
    assert row["values"]["shop_distance"] > 0
    assert "shop_distance" not in row["reasons"]
    client.post("/api/searches", json=search)
    [stored] = HomeStore(database).all()
    page = client.get(f"/api/searches/1/homes/{stored.id}").json()
    shop = next(one for one in page["near"] if one["field"] == "shop_distance")
    assert shop["name"].startswith("Prøvekøb")
    assert shop["bike"] < shop["walk"]
    assert len(shop["point"]) == 2  # so that the map can show it
    assert not page["is_calculating"]


WORK = StopPlace(name="work", address="Prøvegade 1", point=(10.25, 56.15))
DAYCARE = StopPlace(name="daycare", kind=PlaceKind.DAYCARE, on_the_way=True)


def travel(times=5, **changes):
    trip = Trip(name="To work", people=("Ea",), stops=(HOME, "daycare", "work"), times_per_week=times)
    return Travel(places=(WORK, DAYCARE), trips=(trip,)).model_copy(update=changes)


def test_a_change_without_a_new_route_has_its_answer_at_once():
    class Counting(InventedRouter):
        asked = 0

        def legs(self, pairs, *how):
            Counting.asked += 1
            return super().legs(pairs, *how)

    desk, homes = TravelDesk(Roads(Counting())), [home(1, **AARHUS)]
    assert desk.look(homes, travel(), 1)[1].week == WAITS
    desk.wait(10)
    [first] = desk.look(homes, travel(), 1).values()
    asked = Counting.asked
    [often] = desk.look(homes, travel(times=10), 1).values()
    assert not isinstance(first.week, str)
    assert not isinstance(often.week, str)
    assert often.week.minutes == first.week.minutes * 2
    assert Counting.asked == asked
    assert desk.look(homes, travel(bike_speed=Decimal(25)), 1)[1].week == WAITS
    desk.wait(10)


def test_a_fault_of_the_route_planner_leaves_the_rest_of_a_home_alone():
    class Breaks(InventedRouter):
        broken = False

        def legs(self, pairs, *how):
            if self.broken:
                raise RuntimeError("broken")
            return super().legs(pairs, *how)

        def line(self, start, *how):
            if start != (10.2, 56.15):
                raise RuntimeError("broken")
            return super().line(start, *how)

    router = Breaks()
    desk, place = TravelDesk(Roads(router)), home(1, **AARHUS)
    desk.look([place], travel(), 1)
    desk.wait(10)
    [found] = desk.look([place], travel(), 1).values()
    assert not isinstance(found.near, str)
    assert desk.explain(place, travel(), {}) is not None
    assert len(desk.lines(place, travel(), {})) == 1  # of two
    router.broken = True
    # The user looks at another version of the search, so the answers need new routes.
    faster = travel(bike_speed=Decimal(25))
    assert desk.explain(place, faster, {}) is None
    assert desk.lines(place, faster, {}) == []
    assert not isinstance(found.near, Sentence)
    assert desk.by_bike(place, found.near, faster) == {}


def test_a_newer_version_of_a_search_takes_the_place_of_the_old_one(monkeypatch):
    desk, homes = TravelDesk(Roads(InventedRouter())), [home(1, **AARHUS)]
    monkeypatch.setattr(desk._worker, "wake", lambda: None)  # So nothing runs yet.
    desk.look(homes, travel(), 1)
    desk.look(homes, travel(times=2), 1)
    assert desk.progress == (0, 1)
    desk.look(homes, travel(), 2)
    assert desk.progress == (0, 2)


def test_the_whole_way_from_a_search_to_its_ranked_homes(client, save):
    save(1, fields=ListingFields(price=Decimal(3_000_000), **AARHUS))
    save(2, fields=ListingFields(price=Decimal(2_000_000)))
    search = {
        "name": "Test",
        "travel": travel().model_dump(mode="json"),
        "wishes": [{"field": "weekly_travel", "ideal": 0, "worst": 600}],
    }
    url = f"/api/searches/{client.post('/api/searches', json=search).json()['id']}"
    while (answer := client.post("/api/evaluate?search_id=1", json=search).json())["calculates"]:
        time.sleep(0.01)
    values = {row["street"]: row["values"] for row in answer["rows"]}
    assert values["Prøvevej 1"]["weekly_travel"] >= values["Prøvevej 1"]["longest_trip"] > 0
    assert values["Prøvevej 2"]["weekly_travel"] is None
    assert client.get(f"{url}/homes/1").json()["is_calculating"] is False
    groups = client.post("/api/groups?by=region", json=search).json()["groups"]
    assert "weekly_travel" in [median["field"] for median in groups[0]["medians"]]


def test_without_trips_the_fields_do_not_apply(client, save):
    save(1, fields=ListingFields(price=Decimal(3_000_000), **AARHUS))
    search = {"name": "Test"}
    [row] = client.post("/api/evaluate", json=search).json()["rows"]
    assert {"weekly_travel", "longest_trip"} <= set(row["not_applicable"])
    groups = client.post("/api/groups?by=price", json=search).json()["groups"]
    assert "weekly_travel" not in [median["field"] for median in groups[0]["medians"]]


def test_a_person_outside_the_household_is_refused(client):
    body = travel().model_dump(mode="json")
    body["trips"][0]["people"] = ["Nobody"]
    answer = client.post("/api/searches", json={"name": "Test", "travel": body})
    assert answer.status_code == 422
    assert answer.json()["detail"] == {
        "key": "error.search_cannot_be_used",
        "values": ["Nobody in the trip To work is not one of the people in the settings"],
    }


@pytest.fixture
def daycare_search(client, save):
    """A stored search with a trip, and a function that waits for the answer about a home."""
    for number in (1, 2):
        save(number, fields=ListingFields(price=Decimal(3_000_000), **AARHUS))
    body = {"name": "Test", "travel": travel().model_dump(mode="json")}
    url = f"/api/searches/{client.post('/api/searches', json=body).json()['id']}/homes"

    def read(home=1):
        while (house := client.get(f"{url}/{home}").json())["is_calculating"]:
            time.sleep(0.01)
        return house

    return url, read


def test_the_page_of_a_home_explains_its_trips(client, daycare_search):
    url, read = daycare_search
    shown = read()["travel"]
    [trip] = shown["trips"]
    assert trip["stops"] == ["home", "daycare", "work"]
    assert {trip["way"]["mode"], trip["other"]["mode"]} == {"bike", "car"}
    assert trip["weekly"] == pytest.approx(5 * trip["way"]["minutes"], abs=0.5)
    [place] = shown["chosen"]
    assert (place["place"], place["reason"], len(place["options"])) == ("daycare", "on_the_way", 2)
    assert [spot["name"] for spot in shown["spots"]] == ["work", place["name"]]
    routes = client.get(f"{url}/1/routes").json()
    assert [route["points"][-1] for route in routes] == [place["point"], [10.25, 56.15]]


def test_the_user_can_choose_another_place_and_take_it_back(client, daycare_search):
    url, read = daycare_search
    before = read()
    option = before["travel"]["chosen"][0]["options"][0]
    chosen = {"name": option["name"], "point": option["point"]}
    assert client.put(f"{url}/1/places/daycare", json={"chosen": chosen}).status_code == 204
    after = read()
    [place] = after["travel"]["chosen"]
    assert (place["name"], place["reason"]) == (option["name"], "by_user")
    more = after["values"]["weekly_travel"] - before["values"]["weekly_travel"]
    assert more == pytest.approx(option["difference"], abs=1)
    assert read(2)["travel"]["chosen"][0]["reason"] == "on_the_way"
    assert client.put(f"{url}/1/places/daycare", json={"chosen": None}).status_code == 204
    assert read()["travel"] == before["travel"]


def test_a_choice_stays_when_the_home_is_combined_with_another(client, database, daycare_search):
    url, read = daycare_search
    option = read(2)["travel"]["chosen"][0]["options"][0]
    chosen = {"name": option["name"], "point": option["point"]}
    client.put(f"{url}/2/places/daycare", json={"chosen": chosen})
    with database.connect() as db:
        db.execute("UPDATE homes SET same_as = 1 WHERE id = 2")
    assert read(1)["travel"]["chosen"][0]["name"] == option["name"]
    client.put(f"{url}/1/places/daycare", json={"chosen": None})
    assert read(1)["travel"]["chosen"][0]["reason"] == "on_the_way"


def test_only_an_automatic_place_of_the_search_can_be_chosen(client, daycare_search):
    url, _ = daycare_search
    for path in ("1/places/work", "1/places/school", "9/places/daycare"):
        assert client.put(f"{url}/{path}", json={"chosen": None}).status_code == 404


def test_the_school_of_the_district_comes_from_the_register_and_the_map():
    youngest = SchoolDistrict(school="Opdigtet Skole", first_grade="0. klasse", last_grade="6.", starts_at=0)
    oldest = SchoolDistrict(school="Ældre Skole", first_grade="7. klasse", last_grade="9.", starts_at=7)
    districts = SchoolDistricts(districts=(youngest, oldest))
    at = shapely.Point(10.21, 56.15)
    places = Places([Entry(PlaceKind.SCHOOL, name, at) for name in ("Ældre Skole", "Opdigtet Skole")])
    school = StopPlace(name="school", kind=PlaceKind.SCHOOL, in_district=True)
    travel = Travel(
        places=(school,),
        trips=(Trip(name="to school", people=("Ea",), stops=(HOME, "school"), times_per_week=5),),
    )
    in_district = subject(1, registers={"school_district": districts}, **AARHUS).home
    assert with_district(in_district, travel, {}, places)["school"].name == "Opdigtet Skole"
    unchecked = home(2, **AARHUS)
    assert with_district(unchecked, travel, {}, places) == {}
    own = Place(PlaceKind.SCHOOL, "Ældre Skole", (10.21, 56.15))
    assert with_district(in_district, travel, {"school": own}, places) == {"school": own}
