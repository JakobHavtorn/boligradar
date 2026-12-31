import pytest
from fastapi.testclient import TestClient
from tests.app.fake_source import AREA, listing

from boligradar.app.collecting.collector import Collector
from boligradar.app.collecting.source_list import Sources
from boligradar.app.demo.demo import InventedKey, InventedPostcodes, InventedRegister, InventedRoads
from boligradar.app.demo.demo_model import InventedSignIns
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.map_store import MapStore
from boligradar.app.storage.settings import Settings
from boligradar.app.web.api import Services, create_api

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


def test_the_files_of_the_app_come_with_their_type_and_the_worker_is_never_old(client, tmp_path):
    page = tmp_path / "page"
    for name in ("manifest.webmanifest", "worker.js", "not-running.html"):
        (page / name).write_text(name)
    manifest = client.get("/manifest.webmanifest")
    assert manifest.headers["content-type"] == "application/manifest+json"
    worker = client.get("/worker.js")
    assert (worker.text, worker.headers["Cache-Control"]) == ("worker.js", "no-cache")
    assert worker.headers["content-type"].startswith("text/javascript")
    assert "default-src 'self'" in client.get("/not-running.html").headers["Content-Security-Policy"]
    # Any other file name is a view of the page, so no file of the folder can be read by its name.
    assert client.get("/settings.toml").text == "<title>Boligradar</title>"


def test_a_second_start_knows_the_first_by_its_name(client):
    assert client.get("/api/about").json() == {"name": "Boligradar"}
