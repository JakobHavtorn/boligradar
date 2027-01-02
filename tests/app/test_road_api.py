from datetime import date

import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from tests.travel.invented_provider import provider
from tests.travel.invented_roads import EAST, WEST, write_roads
from tests.travel.invented_timetables import write_timetables

from boligradar.app import cli
from boligradar.app.storage.road_store import RoadStore
from boligradar.app.web.road_api import road_routes
from boligradar.model import PlaceKind
from boligradar.travel.network import NetworkError
from boligradar.travel.places import Place
from boligradar.travel.router import Mode

DAYCARE = (10.01, 56.01)


@pytest.fixture
def open_client(tmp_path):
    def open_client(transport):
        roads, api = RoadStore(tmp_path / "roads", lambda: [DAYCARE], transport=transport), FastAPI()
        api.include_router(road_routes(roads))
        return roads, TestClient(api)

    return open_client


def test_the_page_downloads_the_roads(open_client, tmp_path):
    write_roads(tmp_path / "town.osm.pbf")
    roads, client = open_client(provider((tmp_path / "town.osm.pbf").read_bytes()))
    assert client.get("/api/roads").json()["installed"] is None
    assert roads.network() is None
    assert client.post("/api/roads/download").json()["download"] == {"done": 0, "total": 0}
    roads.download.wait(60)
    state = client.get("/api/roads").json()
    assert (state["installed"]["day"], state["download"], state["problem"]) == ("2026-01-02", None, None)
    assert "OpenStreetMap" in state["credit"]
    assert "Bygnings- og Boligregistret" in state["credit"]
    assert state["installed"]["all_daycares"]
    [(_, daycare)] = roads.network().places.by_distance(PlaceKind.DAYCARE, WEST)
    assert daycare == Place(PlaceKind.DAYCARE, "", DAYCARE)
    assert roads.network() is roads.network()
    assert roads.network().router.legs([(WEST, EAST)], Mode.CAR, 18)[0].km == pytest.approx(2, abs=0.05)


def test_a_failed_download_says_why(open_client):
    roads, client = open_client(httpx2.MockTransport(lambda _: httpx2.Response(404)))
    client.post("/api/roads/download")
    roads.download.wait(30)
    assert "404" in client.get("/api/roads").json()["problem"]["values"][0]


def test_a_network_that_cannot_be_read_counts_as_none(open_client, tmp_path):
    (tmp_path / "roads" / "2026-01-02").mkdir(parents=True)
    (tmp_path / "roads" / "2026-01-02" / "info.json").write_text("half")
    roads, client = open_client(None)
    assert client.get("/api/roads").json()["installed"] is None
    assert roads.network() is None


def test_the_roads_can_be_downloaded_without_the_page(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "download_network", lambda folder, *_: folder.mkdir())
    assert cli.main(["--data", str(tmp_path), "download", "roads"]) == 0
    assert (tmp_path / "roads").is_dir()

    def fail(*_):
        raise NetworkError("It answered 500.")

    monkeypatch.setattr(cli, "download_network", fail)
    assert cli.main(["--data", str(tmp_path), "download", "roads"]) == 1
    assert "answered 500" in capsys.readouterr().err


def test_the_page_downloads_the_timetables_after_the_roads(open_client, tmp_path):
    write_roads(tmp_path / "town.osm.pbf")
    write_timetables(tmp_path / "GTFS.zip")
    roads_file, timetables = (tmp_path / "town.osm.pbf").read_bytes(), (tmp_path / "GTFS.zip").read_bytes()

    def answer(request):
        if "rejseplanen" in request.url.host:
            headers = {
                "Last-Modified": "Fri, 01 Jan 2027 06:00:00 GMT",
                "Content-Length": str(len(timetables)),
            }
            return httpx2.Response(200, headers=headers, stream=httpx2.ByteStream(timetables))
        return geofabrik.handle_request(request)

    geofabrik = provider(roads_file)
    roads, client = open_client(httpx2.MockTransport(answer))
    first = client.get("/api/roads/timetables").json()
    assert (first["installed"], first["needs_roads"], first["credit"]) == (
        None,
        True,
        "Timetables from Rejseplanen",
    )
    client.post("/api/roads/timetables/download")
    roads.timetables.wait(60)
    assert "roads first" in client.get("/api/roads/timetables").json()["problem"]["values"][0]
    client.post("/api/roads/download")
    roads.download.wait(60)
    client.post("/api/roads/timetables/download")
    roads.timetables.wait(120)
    state = client.get("/api/roads/timetables").json()
    assert (state["download"], state["problem"], state["needs_roads"]) == (None, None, False)
    assert state["installed"]["downloaded"] == date.today().isoformat()
    assert state["installed"]["last"] == "2027-12-31"
    assert roads.network().info.timetables is not None


def test_the_timetables_can_be_downloaded_without_the_page(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "download_timetables", lambda folder, *_: folder.mkdir())
    assert cli.main(["--data", str(tmp_path), "download", "timetables"]) == 0
    assert "timetables of Rejseplanen" in capsys.readouterr().out
