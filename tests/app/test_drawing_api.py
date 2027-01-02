from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from tests.app.fake_source import FakeSource

from boligradar.app.collecting.collector import Collector
from boligradar.app.collecting.source_list import Sources
from boligradar.app.demo.demo import InventedKey, InventedPostcodes, InventedRegister, InventedRoads
from boligradar.app.demo.demo_model import InventedSignIns
from boligradar.app.storage.map_store import MapStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.app.storage.settings import Settings
from boligradar.app.web.api import Services, create_api
from boligradar.model import ListingFields
from boligradar.registers.base import Unavailable

# In the invented town with the postcode 8000.
SHAPE = [[10.18, 56.13], [10.22, 56.13], [10.22, 56.17], [10.18, 56.17]]


@pytest.fixture
def source():
    return FakeSource()


@pytest.fixture
def collector(database, source):
    return Collector(database, Sources({source.name: lambda: source}))


@pytest.fixture
def open_client(database, collector, tmp_path):
    def open_client(postcodes=None):
        maps = MapStore(tmp_path / "map")
        postcodes = postcodes or InventedPostcodes()
        api = create_api(
            database,
            Settings(),
            collector,
            maps,
            InventedRoads(),
            Services(InventedRegister(), postcodes, {"datafordeler": InventedKey()}),
            InventedSignIns(),
            tmp_path / "no-page",
        )
        return TestClient(api, base_url="http://localhost:8765")

    return open_client


def at(longitude, latitude):
    return ListingFields(price=Decimal(1), latitude=latitude, longitude=longitude)


def region(**changes):
    return {"name": "Drawn", "postcodes": ["8000"], "drawing": SHAPE, **changes}


def test_a_drawing_says_what_it_means_and_collects_nothing(open_client, save, collector, database):
    save(1, fields=at(10.2, 56.15))
    save(2, fields=at(10.3, 56.15))
    save(3)
    client = open_client()
    assert client.get("/api/drawings").json() == {"problem": None}
    answer = client.post("/api/drawings", json={"points": SHAPE}).json()
    assert answer == {
        "drawing": SHAPE,
        "postcodes": ["8000"],
        "new_postcodes": ["8000"],
        "homes": 1,
        "unplaced": 1,
    }
    assert not collector.is_running
    assert SearchStore(database).all() == {}


def test_a_drawing_in_collected_postcodes_needs_no_request(open_client, collector, source):
    client = open_client()
    client.post("/api/searches", json={"name": "A", "regions": [{"name": "Town", "postcodes": ["8000"]}]})
    collector.wait(5)
    asked = []

    def search(area, home_types):
        asked.append(area)
        return iter(())

    source.search = search
    assert client.post("/api/drawings", json={"points": SHAPE}).json()["new_postcodes"] == []
    client.post("/api/searches", json={"name": "B", "regions": [region()]})
    collector.wait(5)
    assert asked == []


def test_a_drawing_that_cannot_be_used_says_why(open_client):
    client = open_client()

    def refusal(points):
        reply = client.post("/api/drawings", json={"points": points})
        return reply.status_code, reply.json()["detail"]

    assert refusal(SHAPE[:2]) == (
        422,
        {"key": "raw", "values": ["The drawing is too small. Draw around the whole area."]},
    )
    assert refusal([SHAPE[0], SHAPE[2], SHAPE[1], SHAPE[3]])[1]["values"][0].startswith(
        "The line crosses itself"
    )
    assert refusal([[x - 9, y] for x, y in SHAPE]) == (
        422,
        {"key": "error.touches_no_postcode", "values": []},
    )


def test_a_register_that_does_not_answer_is_not_an_empty_drawing(open_client):
    class Down(InventedPostcodes):
        problem = "There is no key."

        def lookup(self, questions):
            return [Unavailable("It is down.")] * len(questions)

    client = open_client(Down())
    assert client.get("/api/drawings").json()["problem"] == "There is no key."
    reply = client.post("/api/drawings", json={"points": SHAPE})
    assert (reply.status_code, reply.json()["detail"]) == (503, {"key": "raw", "values": ["It is down."]})


def test_only_homes_inside_count_and_one_without_a_place_has_a_mark(open_client, save):
    save(1, fields=at(10.2, 56.15))
    save(2, fields=at(10.3, 56.15))
    save(3)
    client = open_client()

    def shown(*regions):
        answer = client.post("/api/evaluate", json={"name": "A", "regions": regions}).json()
        return {row["id"]: row["unknown"] for row in answer["rows"]}, answer["regions"]

    assert shown(region()) == ({1: [], 3: [{"key": "mark.place", "values": []}]}, [1])
    # A region of postcodes needs no place.
    town = {"name": "Town", "postcodes": ["8000"]}
    assert shown(region(), town) == ({1: [], 2: [], 3: []}, [1, 3])


def test_a_stored_search_keeps_its_drawing_and_shows_it(open_client):
    client = open_client()
    made = client.post("/api/searches", json={"name": "A", "regions": [region()]}).json()
    assert made["search"]["regions"][0]["drawing"] == SHAPE
    # An export is the same text as the import.
    again = client.post("/api/searches", json=made["search"] | {"name": "B"}).json()
    assert again["search"]["regions"] == made["search"]["regions"]
    [shown] = client.post("/api/regions", json=made["search"]["regions"]).json()["regions"]
    assert shown == {"name": "Drawn", "borders": [[[*SHAPE, SHAPE[0]]]], "missing": []}


@pytest.mark.parametrize(
    "changes",
    [
        {"postcodes": []},
        {"municipalities": ["751"]},
        {"drawing": SHAPE[:2]},
        {"drawing": [SHAPE[0], SHAPE[2], SHAPE[1], SHAPE[3]]},
    ],
)
def test_a_file_with_a_broken_drawing_is_refused(open_client, changes):
    reply = open_client().post("/api/searches", json={"name": "A", "regions": [region(**changes)]})
    assert reply.status_code == 422
