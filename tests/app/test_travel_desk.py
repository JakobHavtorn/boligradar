import time
from decimal import Decimal

from tests.homes import subject

from boligradar.app.demo import InventedRoads, InventedRouter
from boligradar.app.home_store import HomeStore
from boligradar.app.travel_desk import FAILED, NO_NETWORK, NO_POSITION, WAITS, TravelDesk
from boligradar.model import ListingFields, PlaceKind
from boligradar.travel.answers import Answers

AARHUS = {"latitude": 56.15, "longitude": 10.2}


def home(number=1, **fields):
    return subject(number, **fields).home


def test_it_calculates_in_the_background_and_then_has_the_answer():
    desk = TravelDesk(InventedRoads())
    homes = [home(1, **AARHUS), home(2)]
    assert desk.nearest(homes) == {1: WAITS, 2: NO_POSITION}
    desk.wait(10)
    assert desk.progress is None
    found = desk.nearest(homes)[1]
    assert not isinstance(found, str)
    assert found[PlaceKind.SHOP].km > 0
    assert desk.by_bike(homes[0], found)[PlaceKind.SHOP] < found[PlaceKind.SHOP].minutes


class Roads(InventedRoads):
    def __init__(self, router=None):
        super().__init__()
        network = super().network()
        self.opened = router and network._replace(router=router)

    def network(self):
        return self.opened


def test_without_a_network_nothing_waits():
    desk = TravelDesk(Roads())
    assert desk.nearest([home(1, **AARHUS)]) == {1: NO_NETWORK}
    assert desk.progress is None


def test_a_fault_is_not_tried_again_and_does_not_spoil_the_others():
    class Faulty(InventedRouter):
        def legs(self, pairs, *how):
            if any(start == (9.0, 56.0) for start, _ in pairs):
                raise RuntimeError("broken")
            return super().legs(pairs, *how)

    desk = TravelDesk(Roads(Faulty()))
    homes = [home(1, **AARHUS), home(2, latitude=56.0, longitude=9.0), home(3, latitude=56.1, longitude=10)]
    desk.nearest(homes)
    desk.wait(10)
    found = desk.nearest(homes)
    assert found[2] == FAILED
    assert not isinstance(found[1], str)
    assert not isinstance(found[3], str)
    assert desk.progress is None


def test_a_new_network_calculates_again():
    roads = InventedRoads()
    desk, place = TravelDesk(roads), home(1, **AARHUS)
    desk.nearest([place])
    desk.wait(10)
    roads._network = roads.network()._replace(answers=Answers(None))
    assert desk.nearest([place]) == {1: WAITS}
    desk.wait(10)
    assert desk.nearest([place]) != {1: WAITS}


def test_an_answer_that_comes_after_the_look_asks_for_another_look():
    """The rows then say "being calculated", although nothing waits any more."""
    desk = TravelDesk(InventedRoads())
    before = desk.answered
    assert desk.nearest([home(1, **AARHUS)]) == {1: WAITS}
    desk.wait(10)
    assert desk.progress is None
    assert desk.progress_since(before) == (1, 1)
    assert desk.progress_since(desk.answered) is None


def test_a_search_can_have_a_limit_on_a_distance(client, database, save):
    save(1, fields=ListingFields(price=Decimal(3_000_000), **AARHUS))
    search = {"name": "Test", "must": [{"field": "shop_distance", "op": "<=", "value": 50}]}
    first = client.post("/api/evaluate", json=search).json()
    assert first["limits"] == [{"ruled_out": 0, "unknown": 1}]
    assert first["rows"][0]["reasons"]["shop_distance"] == WAITS
    while client.post("/api/evaluate", json=search).json()["calculates"]:
        time.sleep(0.01)
    row = client.post("/api/evaluate", json=search).json()["rows"][0]
    assert row["values"]["shop_distance"] > 0
    assert row["reasons"] == {}
    client.post("/api/searches", json=search)
    [stored] = HomeStore(database).all()
    page = client.get(f"/api/searches/1/homes/{stored.id}").json()
    shop = next(one for one in page["near"] if one["field"] == "shop_distance")
    assert shop["name"].startswith("Prøvekøb")
    assert shop["bike"] < shop["walk"]
    assert not page["is_calculating"]
