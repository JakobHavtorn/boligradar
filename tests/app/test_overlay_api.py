"""The endpoints of the overlays, answered by invented tiles and shapes."""

import httpx2
from fastapi.testclient import TestClient

from boligradar.app.collecting.collector import Collector
from boligradar.app.collecting.source_list import Sources
from boligradar.app.demo.demo import InventedKey, InventedPostcodes, InventedRegister, InventedRoads
from boligradar.app.demo.demo_model import InventedSignIns
from boligradar.app.demo.demo_overlays import InventedOverlays
from boligradar.app.storage.map_store import MapStore
from boligradar.app.storage.settings import Settings
from boligradar.app.web.api import Services, create_api
from boligradar.registers.courier import Courier
from boligradar.registers.overlays import Overlays


def broken_pictures(request: httpx2.Request) -> httpx2.Response:
    return httpx2.Response(500)


def client(database, tmp_path, overlays) -> TestClient:
    api = create_api(
        database,
        Settings(),
        Collector(database, Sources({})),
        MapStore(tmp_path / "map"),
        InventedRoads(),
        Services(InventedRegister(), InventedPostcodes(), {"datafordeler": InventedKey()}, overlays=overlays),
        InventedSignIns(),
        tmp_path / "no-page",
    )
    return TestClient(api, base_url="http://localhost:8765")


def test_the_page_offers_each_overlay_with_its_source_and_its_date(database, tmp_path):
    answer = client(database, tmp_path, InventedOverlays()).get("/api/overlays").json()
    assert [(one["id"], one["kind"]) for one in answer] == [
        ("noise", "tiles"),
        ("soil", "shapes"),
        ("flooding", "shapes"),
        ("nature", "shapes"),
        ("aerial", "tiles"),
    ]
    noise, *_, aerial = answer
    assert noise["credit"] == "Støj: Støjkortlægning 2022, Miljøstyrelsen"
    assert noise["date"] == "2022"
    assert noise["legend"][0] == {"key": "55", "colour": "#fdfd00"}
    assert aerial["date"] == "2026"
    assert answer[1]["date"] is None  # the page says that this register is updated all the time


def test_without_a_service_there_are_no_overlays(database, tmp_path):
    assert client(database, tmp_path, None).get("/api/overlays").json() == []


def test_a_tile_comes_from_the_server_with_the_invented_pictures(database, tmp_path):
    page = client(database, tmp_path, InventedOverlays())
    answer = page.get("/api/overlays/noise/tiles/15/17312/10178")
    assert answer.status_code == 200
    assert answer.headers["content-type"].startswith("image/png")
    assert answer.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert "immutable" in answer.headers["Cache-Control"]
    assert (
        page.get("/api/overlays/aerial/tiles/15/17312/10178").headers["content-type"].startswith("image/jpeg")
    )
    assert page.get("/api/overlays/other/tiles/15/0/0").status_code == 404
    assert page.get("/api/overlays/noise/tiles/30/0/0").status_code == 404


def test_shapes_come_from_the_server_as_geojson(database, tmp_path):
    page = client(database, tmp_path, InventedOverlays())
    answer = page.get("/api/overlays/soil/shapes/13/4328/2544")
    assert answer.status_code == 200
    [feature] = answer.json()["features"]
    assert feature["properties"]["status"] == "documented"
    assert feature["geometry"]["type"] == "Polygon"
    assert feature["geometry"]["coordinates"][0][0] == [10.05, 56.25]
    assert page.get("/api/overlays/nature/shapes/13/4328/2544").json()["features"][0]["properties"] == {
        "type": "meadow"
    }


def test_a_service_that_does_not_answer_is_no_empty_answer(database, tmp_path):
    overlays = Overlays(
        tmp_path,
        noise=Courier("The noise map", "https://noise.example", httpx2.MockTransport(broken_pictures)),
    )
    page = client(database, tmp_path, overlays)
    answer = page.get("/api/overlays/noise/tiles/15/17312/10178")
    assert answer.status_code == 503
    assert "noise map" in answer.json()["detail"]
    assert page.get("/api/overlays/noise/tiles/8/100/100").status_code == 204
