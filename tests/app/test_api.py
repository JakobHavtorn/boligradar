import pytest
from fastapi.testclient import TestClient
from tests.app.fake_source import AREA, listing

from boligradar.app.api import Services, create_api
from boligradar.app.collector import Collector
from boligradar.app.demo import InventedKey, InventedPostcodes, InventedRegister, InventedRoads
from boligradar.app.demo_model import InventedSignIns
from boligradar.app.home_store import HomeStore, now
from boligradar.app.map_store import MapStore
from boligradar.app.settings import Settings
from boligradar.app.source_list import Sources

ADDRESS = "http://localhost:8765"


@pytest.fixture
def client(database, tmp_path):
    for number in range(1, 4):
        HomeStore(database).save_ref(listing(number), AREA, now())
    page = tmp_path / "page"
    (page / "assets").mkdir(parents=True)
    (page / "index.html").write_text("<title>Boligradar</title>")
    return TestClient(
        create_api(
            database,
            Settings(),
            Collector(database, Sources({})),
            MapStore(page / "map"),
            InventedRoads(),
            Services(InventedRegister(), InventedPostcodes(), {"datafordeler": InventedKey()}),
            InventedSignIns(),
            page,
        ),
        base_url=ADDRESS,
    )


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
    assert client.get("/api/searches", headers=headers).status_code == status
    assert client.get("/", headers=headers).status_code == status


def test_the_browser_may_contact_only_this_computer_and_the_servers_of_photos(client):
    policy = client.get("/searches/1").headers["Content-Security-Policy"]
    assert "default-src 'self'" in policy
    outside = [part for part in policy.split("; ") if "http" in part]
    assert [part.split()[0] for part in outside] == ["img-src"]
    assert "https://cdn.danbolig.dk" in outside[0]
    assert "https: " not in f"{outside[0]} "
