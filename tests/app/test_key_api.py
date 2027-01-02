import logging
import stat
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from tests.app.fake_source import AREA, listing

from boligradar.app.collecting.collector import Collector
from boligradar.app.collecting.look_up import Registers
from boligradar.app.collecting.source_list import Sources
from boligradar.app.demo.demo import InventedBorders, InventedPostcodes, InventedRegister, InventedRoads
from boligradar.app.demo.demo_model import InventedSignIns
from boligradar.app.keys import DATAFORDELER, DATAFORSYNINGEN, KEYS, KeyDesk
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.map_store import MapStore
from boligradar.app.storage.settings import DATAFORSYNINGEN_TOKEN_FILE, REGISTER_KEY_FILE, Settings
from boligradar.app.web.api import Services, create_api
from boligradar.registers.datafordeler import KeyState

OLD, NEW = "old-secret-key-1111", "new-secret-key-2222"
TODAY = datetime(2026, 6, 1, 12, tzinfo=UTC)


class Service:
    """Accepts the keys in `good`."""

    def __init__(self, folder, file=REGISTER_KEY_FILE):
        self.file = folder / file
        self.good = {OLD}
        self.is_down = False

    def key_state(self, *, try_now=False):
        return self.try_key(self.file.read_text())

    def try_key(self, key):
        if self.is_down:
            return KeyState.UNKNOWN
        return KeyState.WORKS if key in self.good else KeyState.REFUSED


@pytest.fixture
def service(tmp_path):
    return Service(tmp_path)


@pytest.fixture
def collector(database):
    return Collector(database, Sources({}), registers=Registers(InventedRegister(), InventedBorders()))


@pytest.fixture
def client(database, tmp_path, service, collector):
    api = create_api(
        database,
        Settings(),
        collector,
        MapStore(tmp_path / "map"),
        InventedRoads(),
        Services(InventedRegister(), InventedPostcodes(), {DATAFORDELER: service}),
        InventedSignIns(),
        tmp_path / "no-page",
    )
    return TestClient(api, base_url="http://localhost:8765")


URL = f"/api/keys/{DATAFORDELER}"


def only_key(client):
    [key] = client.get("/api/keys").json()
    return key


def test_a_missing_key_tells_what_it_is_for(client):
    key = only_key(client)
    assert (key["state"], key["tail"], key["added"], key["is_hidden"]) == ("missing", None, None, False)
    assert key["account_url"].startswith("https://portal.datafordeler.dk/")
    assert "map" in key["without"]
    assert client.post(f"{URL}/hide").json()["is_hidden"]


def test_an_added_key_is_tried_and_looks_up_what_had_to_wait(client, database, collector, tmp_path):
    HomeStore(database).save_ref(listing(1), AREA, now())
    client.post(f"{URL}/hide")
    key = client.put(URL, json={"key": f" {OLD}\n", "made": "2026-01-31"}).json()
    assert (key["state"], key["tail"], key["ends"]) == ("works", "1111", "2028-01-31")
    assert key["added"]
    assert key["worked"]
    assert not key["is_hidden"]
    file = tmp_path / REGISTER_KEY_FILE
    assert file.read_text() == OLD
    assert stat.S_IMODE(file.stat().st_mode) == 0o600
    collector.wait(5)
    [home] = HomeStore(database).all()
    assert home.address_lookup is not None


def test_a_file_from_before_this_page_still_works(client, tmp_path):
    (tmp_path / REGISTER_KEY_FILE).write_text(OLD)
    key = only_key(client)
    assert (key["state"], key["added"], key["made"], key["ends"]) == ("works", None, None, None)
    assert client.put(f"{URL}/made", json={"made": "2025-03-01"}).json()["ends"] == "2027-03-01"


def test_a_new_key_waits_until_it_works(client, service, tmp_path):
    client.put(URL, json={"key": OLD, "made": "2025-01-01"})
    key = client.put(URL, json={"key": NEW, "made": "2026-01-01"}).json()
    assert (key["state"], key["tail"], key["ends"]) == ("works", "1111", "2027-01-01")
    assert key["new"] == {"state": "refused", "tail": "2222"}
    service.good.add(NEW)
    key = client.post(f"{URL}/test").json()
    assert (key["state"], key["tail"], key["ends"], key["new"]) == ("works", "2222", "2028-01-01", None)
    assert (tmp_path / REGISTER_KEY_FILE).read_text() == NEW
    assert [one.name for one in tmp_path.glob(f"{REGISTER_KEY_FILE}*")] == [REGISTER_KEY_FILE]


def test_the_user_can_use_a_new_key_at_once_or_drop_it(client):
    client.put(URL, json={"key": OLD})
    client.put(URL, json={"key": NEW})
    key = client.delete(f"{URL}/new").json()
    assert (key["tail"], key["new"]) == ("1111", None)
    assert client.post(f"{URL}/new").status_code == 422
    client.put(URL, json={"key": NEW})
    key = client.post(f"{URL}/new").json()
    assert (key["state"], key["tail"], key["new"]) == ("refused", "2222", None)


def test_a_removed_key_is_gone_and_nobody_asks_for_it(client, tmp_path):
    client.put(URL, json={"key": OLD, "made": "2026-01-01"})
    client.put(URL, json={"key": NEW})
    key = client.delete(URL).json()
    assert (key["state"], key["made"], key["new"], key["is_hidden"]) == ("missing", None, None, True)
    assert not list(tmp_path.glob(f"{REGISTER_KEY_FILE}*"))


def test_a_test_tells_a_bad_key_from_a_service_that_is_down(client, service):
    client.put(URL, json={"key": OLD})
    service.is_down = True
    assert client.post(f"{URL}/test").json()["state"] == "unknown"
    service.is_down, service.good = False, set()
    assert client.post(f"{URL}/test").json()["state"] == "refused"


@pytest.mark.parametrize(
    "body",
    [{"key": ""}, {"key": "a key"}, {"key": "a\nb"}, {"key": "x" * 1001}, {"key": OLD, "made": "2999-01-01"}],
)
def test_what_is_no_key_is_refused(client, body):
    assert client.put(URL, json=body).status_code == 422
    assert only_key(client)["state"] == "missing"


def test_an_unknown_name_and_another_website_are_refused(client):
    assert client.put("/api/keys/other", json={"key": OLD}).status_code == 404
    headers = {"Origin": "https://evil.example"}
    assert client.put(URL, json={"key": OLD}, headers=headers).status_code == 403


def test_the_key_of_dataforsyningen_is_one_of_its_own(database, tmp_path, service, collector):
    """It is not the key of Datafordeler, it has its own file, and a short life warns early."""
    aerial = Service(tmp_path, DATAFORSYNINGEN_TOKEN_FILE)
    api = create_api(
        database,
        Settings(),
        collector,
        MapStore(tmp_path / "map"),
        InventedRoads(),
        Services(
            InventedRegister(),
            InventedPostcodes(),
            {DATAFORDELER: service, DATAFORSYNINGEN: aerial},
        ),
        InventedSignIns(),
        tmp_path / "no-page",
    )
    client = TestClient(api, base_url="http://localhost:8765")
    keys = {one["id"]: one for one in client.get("/api/keys").json()}
    assert keys[DATAFORSYNINGEN]["state"] == "missing"
    assert "aerial photo" in keys[DATAFORSYNINGEN]["without"]
    assert keys[DATAFORSYNINGEN]["account_url"] == "https://auth.dataforsyningen.dk/manage/keys"
    token = f"/api/keys/{DATAFORSYNINGEN}"
    fresh = (now() - timedelta(days=3)).date()  # 11 of the 14 days are left
    key = client.put(token, json={"key": OLD, "made": fresh.isoformat()}).json()
    assert (key["state"], key["ends"], key["is_ending"]) == (
        "works",
        (fresh + timedelta(days=14)).isoformat(),
        False,
    )
    key = client.put(f"{token}/made", json={"made": (now() - timedelta(days=9)).date().isoformat()}).json()
    assert key["is_ending"]  # 5 of the 14 days are left, so the page warns
    assert (tmp_path / DATAFORSYNINGEN_TOKEN_FILE).read_text() == OLD
    assert (tmp_path / REGISTER_KEY_FILE).exists() is False  # the token has its own file


def test_no_key_leaves_its_file(client, service, tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    search = client.post("/api/searches", json={"name": "A"}).json()
    said = [
        client.put(URL, json={"key": OLD}),
        client.put(URL, json={"key": NEW}),
        client.post(f"{URL}/test"),
        client.get("/api/keys"),
        client.get("/api/searches"),
        client.get(f"/api/searches/{search['id']}/homes"),
        client.put(URL, json={"key": OLD, "made": "no day"}),
        client.put(URL, json={"key": f"{NEW} and more"}),
        client.put(URL, json=[OLD]),
    ]
    places = [answer.text for answer in said] + [caplog.text]
    keys = {REGISTER_KEY_FILE, f"{REGISTER_KEY_FILE}.new"}
    files = [file for file in tmp_path.rglob("*") if file.is_file() and file.name not in keys]
    assert files
    places += [file.read_bytes().decode(errors="replace") for file in files]
    for key in (OLD, NEW):
        assert not [place for place in places if key in place]


def desk(database, service, tmp_path, days, **changes):
    [kind] = [one for one in KEYS if one.id == DATAFORDELER]
    return KeyDesk(
        database,
        tmp_path,
        {DATAFORDELER: service},
        lambda: None,
        lambda: TODAY + timedelta(days=days),
        [kind._replace(**changes)],
    )


@pytest.mark.parametrize(("days", "is_ending"), [(-31, False), (-30, True), (5, True)])
def test_the_page_warns_30_days_before_a_key_ends(database, service, tmp_path, days, is_ending):
    made = date(2024, 6, 1)
    assert desk(database, service, tmp_path, days).add(DATAFORDELER, OLD, made).is_ending is is_ending


def test_a_key_that_nobody_uses_ends_too(database, service, tmp_path):
    changes = {"lasts_years": None, "unused_months": 12}
    desk(database, service, tmp_path, 0, **changes).add(DATAFORDELER, OLD, None)
    service.is_down = True
    key = desk(database, service, tmp_path, 340, **changes).get(DATAFORDELER)
    assert (key.ends, key.is_ending) == (date(2027, 6, 1), True)


@pytest.mark.parametrize(("made", "ends"), [("2024-02-29", "2026-02-28"), ("2024-12-31", "2026-12-31")])
def test_two_years_can_end_on_a_shorter_month(database, service, tmp_path, made, ends):
    key = desk(database, service, tmp_path, 0).add(DATAFORDELER, OLD, date.fromisoformat(made))
    assert key.ends == date.fromisoformat(ends)
