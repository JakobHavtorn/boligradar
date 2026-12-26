import pytest
from fastapi.testclient import TestClient
from tests.app.fake_source import AREA, listing

from boligradar.app.api import create_api
from boligradar.app.home_store import HomeStore, now

ADDRESS = "http://localhost:8765"


@pytest.fixture
def client(database, tmp_path):
    for number in range(1, 4):
        HomeStore(database).save_ref(listing(number), AREA, now())
    page = tmp_path / "page"
    (page / "assets").mkdir(parents=True)
    (page / "index.html").write_text("<title>Boligradar</title>")
    return TestClient(create_api(database, page), base_url=ADDRESS)


def test_lists_homes_from_the_database(client):
    homes = client.get("/api/homes").json()
    assert len(homes) == 3
    assert {"street", "home_type", "price", "living_area", "rooms"} <= homes[0].keys()


def test_opens_one_home(client):
    assert client.get("/api/homes/2").json()["id"] == 2
    assert client.get("/api/homes/99").status_code == 404


def test_every_view_of_the_page_has_an_address(client):
    assert "Boligradar" in client.get("/homes/2").text
    assert client.get("/api/unknown").status_code == 404


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({}, 200),
        ({"Origin": ADDRESS}, 200),
        ({"Host": "127.0.0.1:8765"}, 200),
        ({"Host": "attacker.example"}, 403),
        ({"Host": "localhost.attacker.example:8765"}, 403),
        ({"Origin": "https://attacker.example"}, 403),
        ({"Origin": "http://localhost:3000"}, 403),
        ({"Origin": "null"}, 403),
    ],
)
def test_only_the_own_page_gets_an_answer(client, headers, status):
    assert client.get("/api/homes", headers=headers).status_code == status
    assert client.get("/", headers=headers).status_code == status
