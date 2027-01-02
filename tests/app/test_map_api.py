import gzip
import threading
from datetime import UTC, datetime, timedelta
from functools import partial

import httpx2
import pytest
from fastapi.testclient import TestClient

from boligradar.app.collecting.collector import Collector
from boligradar.app.collecting.source_list import Sources
from boligradar.app.demo.demo import (
    InventedBorders,
    InventedKey,
    InventedPostcodes,
    InventedRegister,
    InventedRoads,
)
from boligradar.app.demo.demo_map import invented_map_provider
from boligradar.app.demo.demo_model import InventedSignIns
from boligradar.app.storage.border_store import look_up_borders
from boligradar.app.storage.map_store import MapStore
from boligradar.app.storage.settings import Settings
from boligradar.app.web.api import Services, create_api
from boligradar.model import in_english, unkeyed
from boligradar.registers.base import Unavailable

DAY = datetime(2026, 1, 1, tzinfo=UTC)


def at_day(number):
    return DAY + timedelta(days=number)


REGION = {"name": "Town", "postcodes": ["8000", "9999"]}


@pytest.fixture
def open_client(database, tmp_path):
    def open_client(maps):
        api = create_api(
            database,
            Settings(),
            Collector(database, Sources({})),
            maps,
            InventedRoads(),
            Services(InventedRegister(), InventedPostcodes(), {"datafordeler": InventedKey()}),
            InventedSignIns(),
            tmp_path / "no-page",
        )
        return TestClient(api, base_url="http://localhost:8765")

    return open_client


def test_the_page_downloads_the_map_and_reads_its_tiles(open_client, tmp_path):
    maps = MapStore(tmp_path / "map", invented_map_provider())
    client = open_client(maps)
    assert client.get("/api/map").json() == {"installed": None, "download": None, "problem": None}
    assert client.get("/api/map/tiles/20260102/0/0/0").status_code == 404
    assert client.post("/api/map/download").json()["download"] == {"done": 0, "total": 0}
    maps.download.wait(30)
    state = client.get("/api/map").json()
    assert state["installed"]["day"] == "2026-01-02"
    assert state["download"] is None
    tile = client.get("/api/map/tiles/20260102/15/17300/10200")
    assert b"earth" in tile.content  # The client unpacks it.
    assert "immutable" in tile.headers["Cache-Control"]
    assert client.get("/api/map/tiles/20260102/15/0/0").status_code == 204
    assert client.get("/api/map/tiles/20250101/0/0/0").status_code == 404


def test_only_the_own_page_can_start_a_download(open_client, tmp_path):
    client = open_client(MapStore(tmp_path / "map", invented_map_provider()))
    reply = client.post("/api/map/download", headers={"Origin": "https://example.com"})
    assert reply.status_code == 403


def test_a_failed_download_says_why(open_client, tmp_path):
    maps = MapStore(tmp_path / "map", httpx2.MockTransport(lambda request: httpx2.Response(500)))
    client = open_client(maps)
    client.post("/api/map/download")
    maps.download.wait(30)
    state = client.get("/api/map").json()
    assert state["download"] is None
    assert "no list of maps" in state["problem"]["values"][0]


def test_the_user_can_stop_a_download(open_client, tmp_path):
    asked, may_go_on = threading.Event(), threading.Event()
    provider = invented_map_provider()

    def slowly(request):
        asked.set()
        may_go_on.wait(10)
        return provider.handle_request(request)

    maps = MapStore(tmp_path / "map", httpx2.MockTransport(slowly))
    client = open_client(maps)
    client.post("/api/map/download")
    asked.wait(10)
    client.delete("/api/map/download")
    may_go_on.set()
    maps.download.wait(30)
    assert client.get("/api/map").json() == {"installed": None, "download": None, "problem": None}
    assert not list(tmp_path.glob("map*"))


def test_a_file_that_is_not_a_map_counts_as_no_map(open_client, tmp_path):
    (tmp_path / "map").write_bytes(gzip.compress(b"something else"))
    assert open_client(MapStore(tmp_path / "map")).get("/api/map").json()["installed"] is None


def test_a_region_shows_its_borders_and_names_what_is_missing(database, client):
    client.post("/api/searches", json={"name": "A", "regions": [REGION]})

    def region():
        [found] = client.post("/api/regions", json=[REGION]).json()["regions"]
        return len(found["borders"]), found["missing"]

    class Counting(InventedBorders):
        asked = 0

        def lookup(self, questions):
            self.asked += len(questions)
            return super().lookup(questions)

    class Down(InventedBorders):
        def lookup(self, questions):
            return [Unavailable("It is down.")] * len(questions)

    assert region() == (0, ["8000", "9999"])
    assert in_english(look_up_borders(Down(), database, lambda: DAY) or unkeyed("")) == "It is down."
    register = Counting()
    for day in (0, 29, 31):
        assert look_up_borders(register, database, partial(at_day, day)) is None
    assert region() == (1, ["9999"])
    # Both areas once, and the one that was not found again after a month.
    assert register.asked == 3
