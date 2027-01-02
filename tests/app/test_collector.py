import threading
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from tests.app.fake_source import FakeAgent, FakeSource, listing

from boligradar.app.collecting.collector import Collector
from boligradar.app.collecting.keep_fresh import CHECK_EVERY, KeepFresh
from boligradar.app.collecting.look_up import Registers
from boligradar.app.collecting.source_list import Sources
from boligradar.app.demo.demo import (
    InventedBorders,
    InventedKey,
    InventedPostcodes,
    InventedRegister,
    InventedRoads,
)
from boligradar.app.demo.demo_model import InventedSignIns
from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.map_store import MapStore
from boligradar.app.storage.run_store import RunStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.app.storage.settings import Settings
from boligradar.app.storage.site_store import Checking, SiteCheck
from boligradar.app.web.api import Services, create_api
from boligradar.model import DEFAULT_HOME_TYPES, Area, HomeType, Status, WarningKind, in_english, unkeyed
from boligradar.registers.base import NotFound, Unavailable
from boligradar.search.search import Region, Search
from boligradar.sources.base import AreaNotCovered, SourceBlocked, SourceUnavailable

FIRST, SECOND = Area.parse("postcode:8000"), Area.parse("postcode:8700")
REGIONS = [{"name": "Both", "postcodes": ["8000", "8700"]}]


class Clock:
    def __init__(self):
        self.time = datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self):
        return self.time


class RecordingSource(FakeSource):
    """Remembers the areas that it had to search. It waits before each home while `gate` is closed."""

    def __init__(self, *homes):
        super().__init__(*homes)
        self.areas = []
        self.gate = threading.Event()
        self.gate.set()

    def search(self, area, home_types):
        self.areas.append(str(area))
        for home in super().search(area, home_types):
            assert self.gate.wait(5)
            yield home


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def source():
    return RecordingSource(listing(1), listing(2, own=False))


@pytest.fixture
def collector(database, source, clock):
    return Collector(database, Sources({source.name: lambda: source}), clock)


@pytest.fixture
def client(database, collector, tmp_path):
    api = create_api(
        database,
        Settings(),
        collector,
        MapStore(tmp_path / "map"),
        InventedRoads(),
        Services(InventedRegister(), InventedPostcodes(), {"datafordeler": InventedKey()}),
        InventedSignIns(),
        tmp_path / "no-page",
    )
    return TestClient(api, base_url="http://localhost:8765")


def test_a_new_region_is_collected_once_even_when_two_searches_have_it(client, collector, source):
    for name in ("A", "B"):
        client.post("/api/searches", json={"name": name, "regions": REGIONS})
        collector.wait(5)
    assert source.areas == [str(FIRST), str(SECOND)]
    client.post("/api/collection")
    collector.wait(5)
    assert source.areas == [str(FIRST), str(SECOND)] * 2


def test_a_changed_search_collects_only_its_new_region(client, collector, source):
    made = client.post(
        "/api/searches", json={"name": "A", "regions": [{"name": "One", "postcodes": ["8000"]}]}
    )
    collector.wait(5)
    client.put(f"/api/searches/{made.json()['id']}", json={"name": "A", "regions": REGIONS})
    collector.wait(5)
    assert source.areas == [str(FIRST), str(SECOND)]


JUST_BELOW, JUST_ABOVE = timedelta(hours=6) - timedelta(minutes=1), timedelta(hours=6, minutes=1)
ONE = [{"name": "One", "postcodes": ["8000"]}]


def check_at_start(client, collector, clock):
    with client:
        collector.wait(5)


def check_from_the_page(client, collector, clock):
    client.post("/api/collection/due")
    collector.wait(5)


def check_every_15_minutes(client, collector, clock):
    looks = KeepFresh(lambda: collector.collect_due({FIRST: DEFAULT_HOME_TYPES}), clock)
    clock.time += CHECK_EVERY
    assert looks.look()
    collector.wait(5)


@pytest.mark.parametrize("check", [check_at_start, check_from_the_page, check_every_15_minutes])
@pytest.mark.parametrize(("age", "runs"), [(JUST_BELOW, 1), (JUST_ABOVE, 2)])
def test_a_region_is_collected_again_when_its_last_run_is_more_than_6_hours_old(
    client, collector, source, clock, check, age, runs
):
    client.post("/api/searches", json={"name": "A", "regions": ONE})
    collector.wait(5)
    clock.time += age - (CHECK_EVERY if check is check_every_15_minutes else timedelta())
    check(client, collector, clock)
    assert len(source.areas) == runs


def test_the_check_follows_the_clock_of_the_wall_every_15_minutes(clock):
    checks = []
    looks = KeepFresh(lambda: checks.append(clock()), clock)
    clock.time += CHECK_EVERY - timedelta(seconds=1)
    assert not looks.look()
    clock.time += timedelta(seconds=1)
    assert looks.look()
    clock.time += timedelta(hours=8)  # the computer slept
    assert looks.look()
    assert not looks.look()
    assert len(checks) == 2


def test_the_check_runs_in_its_own_thread_until_it_stops(clock):
    looked = threading.Event()
    looks = KeepFresh(looked.set, clock, look_every=0.01)
    looks.start()
    clock.time += CHECK_EVERY
    assert looked.wait(5)
    looks.stop()


class OtherSource(RecordingSource):
    name = "other"


def test_a_source_that_is_down_for_a_day_gets_no_requests_and_makes_no_other_source_collect(database, clock):
    down, up = RecordingSource(listing(1)), OtherSource(listing(2))
    both = Collector(database, Sources({down.name: lambda: down, up.name: lambda: up}), clock)
    wanted = {FIRST: DEFAULT_HOME_TYPES}
    both.collect_all(wanted)
    both.wait(5)
    down.homes = [SourceBlocked("answered 403")]
    clock.time += timedelta(minutes=1)
    both.collect_all(wanted)
    both.wait(5)
    assert (len(down.areas), len(up.areas)) == (2, 2)
    for _ in range(4 * 24):
        clock.time += CHECK_EVERY
        both.collect_due(wanted)
        both.wait(5)
    assert len(down.areas) == 2
    assert len(up.areas) == 2 + 3  # at the first check after each 6 hours


def test_a_source_that_is_down_makes_no_other_source_collect_again_after_a_restart(database, clock):
    down, up = RecordingSource(SourceBlocked("answered 403")), OtherSource(listing(2))
    wanted = dict.fromkeys((FIRST, SECOND), DEFAULT_HOME_TYPES)
    for _ in range(3):
        started = Collector(database, Sources({down.name: lambda: down, up.name: lambda: up}), clock)
        started.collect_due(wanted)
        started.wait(5)
        clock.time += timedelta(minutes=10)
    assert len(up.areas) == 2


def test_an_index_that_does_not_cover_a_region_never_makes_it_due(database, source, clock):
    source.homes = [AreaNotCovered("no page for this postcode")]
    wanted = {FIRST: DEFAULT_HOME_TYPES}
    first = Collector(database, Sources({source.name: lambda: source}), clock)
    first.collect_due(wanted)
    first.wait(5)
    clock.time += timedelta(days=2)
    later = Collector(database, Sources({source.name: lambda: source}), clock)
    later.collect_due(wanted)
    later.wait(5)
    assert len(source.areas) == 1


def test_a_run_that_was_not_complete_is_tried_again_after_6_hours_and_not_before(database, source, clock):
    wanted = {FIRST: DEFAULT_HOME_TYPES}
    source.homes = [SourceUnavailable("answered 500")]
    first = Collector(database, Sources({source.name: lambda: source}), clock)
    first.collect_due(wanted)
    first.wait(5)
    restarted = Collector(database, Sources({source.name: lambda: source}), clock)
    clock.time += JUST_BELOW
    restarted.collect_due(wanted)
    restarted.wait(5)
    assert len(source.areas) == 1
    clock.time += JUST_ABOVE - JUST_BELOW
    restarted.collect_due(wanted)
    restarted.wait(5)
    assert len(source.areas) == 2


def test_two_tabs_at_once_start_one_collection(client, collector, source, clock):
    client.post("/api/searches", json={"name": "A", "regions": ONE})
    collector.wait(5)
    clock.time += JUST_ABOVE
    source.gate.clear()
    for _ in range(2):
        assert client.post("/api/collection/due").json()["is_running"]
    source.gate.set()
    collector.wait(5)
    assert len(source.areas) == 2


def test_the_page_can_follow_a_collection_and_see_homes_arrive(client, collector, source):
    source.gate.clear()
    client.post("/api/searches", json={"name": "A", "regions": REGIONS})
    running = client.get("/api/collection").json()
    assert running["is_running"]
    assert running["sources"] == ["fake"]
    source.gate.set()
    collector.wait(5)
    done = client.get("/api/collection").json()
    assert (done["is_running"], done["activity"], done["waiting"]) == (False, None, 0)
    assert [area["area"]["code"] for area in done["areas"]] == ["8000", "8700"]
    assert done["areas"][0]["last_complete"].startswith("2026-01-01")


def test_a_home_is_in_the_list_before_the_run_is_complete(client, collector, source):
    waited = threading.Event()
    read = source.read

    def slow_read(ref):
        assert waited.wait(5)
        return read(ref)

    source.read = slow_read
    search = {"name": "A", "regions": REGIONS}
    client.post("/api/searches", json=search)
    for _ in range(500):
        activity = client.get("/api/collection").json()["activity"]
        if activity and activity["pages"] is not None:
            break
    assert (activity["found"], activity["pages_read"], activity["pages"]) == (2, 0, 1)
    assert client.post("/api/evaluate", json=search).json()["considered"] == 2
    waited.set()
    collector.wait(5)


def test_a_warning_reaches_the_page_with_its_kind_site_and_homes(client, collector, source, database):
    source.pages["1"] = None
    client.post("/api/searches", json={"name": "A", "regions": [{"name": "One", "postcodes": ["8000"]}]})
    collector.wait(5)
    [area] = client.get("/api/collection").json()["areas"]
    assert (area["failed"], area["message"]) == (False, [])
    assert area["warnings"] == [
        {
            "kind": "no_page",
            "site": "fake",
            "homes": ["Prøvevej 1, 8000"],
            "note": {"key": "warn.no_page", "values": ["fake", "1"]},
        }
    ]
    # A run from the time of stored sentences shows them as their own lines, in the chosen language.
    with database.connect() as db:
        db.execute('UPDATE runs SET message = \'[{"key": "run.no_page", "values": ["fake", "1"]}]\'')
    [area] = client.get("/api/collection").json()["areas"]
    assert (area["failed"], area["warnings"]) == (False, [])
    assert area["message"] == [{"key": "run.no_page", "values": ["fake", "1"]}]
    # A run from before the keys holds one English text, which stays as it is.
    with database.connect() as db:
        db.execute("UPDATE runs SET message = 'The site of fake has no page for 1 home.'")
    [area] = client.get("/api/collection").json()["areas"]
    assert area["warnings"] == []
    assert area["message"] == [
        {"key": "raw", "values": ["The site of fake has no page for 1 home."]},
    ]


def test_a_source_that_blocks_gets_no_more_requests_until_the_user_asks(client, collector, source, database):
    collector.collect_all({FIRST: DEFAULT_HOME_TYPES})
    collector.wait(5)
    source.homes = [SourceBlocked("answered 403")]
    made = client.post("/api/searches", json={"name": "A", "regions": REGIONS}).json()
    collector.wait(5)
    collector.collect_all(dict.fromkeys([FIRST, SECOND], DEFAULT_HOME_TYPES))
    collector.wait(5)
    tried = len(source.areas)
    client.put(f"/api/searches/{made['id']}", json={"name": "New name", "regions": REGIONS})
    collector.wait(5)
    assert len(source.areas) == tried
    [first, _] = client.get("/api/collection").json()["areas"]
    assert (first["failed"], first["message"]) == (
        True,
        [{"key": "raw", "values": ["answered 403"]}],
    )
    assert first["last_complete"] is not None
    assert {home.status for home in HomeStore(database).all()} == {Status.FOR_SALE}
    client.post("/api/collection")
    collector.wait(5)
    assert len(source.areas) == tried + 1


def test_another_collection_gives_a_reason_and_no_requests(client, collector, source, database):
    with database.collecting():
        client.post("/api/searches", json={"name": "A", "regions": REGIONS})
        collector.wait(5)
    state = client.get("/api/collection").json()
    assert "Another collection runs" in state["problem"]["values"][0]
    assert (state["is_running"], state["waiting"], source.areas) == (False, 0, [])


def test_a_new_home_type_is_collected_in_an_area_that_we_know(client, collector, source, clock):
    region = [{"name": "One", "postcodes": ["8000"]}]
    source.homes = [listing(1), listing(2, home_type=HomeType.APARTMENT)]
    first = client.post("/api/searches", json={"name": "A", "regions": region}).json()
    collector.wait(5)
    considered = client.post("/api/evaluate", json={"name": "A", "home_types": list(HomeType)}).json()
    assert (source.areas, considered["considered"]) == ([str(FIRST)], 1)
    search = {"name": "B", "regions": region, "home_types": ["apartment"]}
    client.post("/api/searches", json=search)
    collector.wait(5)
    # One run collects what both searches need, so that neither search asks for the area again.
    clock.time += timedelta(hours=1)
    client.put(f"/api/searches/{first['id']}", json=first["search"])
    collector.wait(5)
    assert source.areas == [str(FIRST)] * 2
    assert client.post("/api/evaluate", json=search).json()["considered"] == 1
    [area] = client.get("/api/collection").json()["areas"]
    assert area["last_complete"] is not None


def test_a_run_that_stopped_with_the_program_starts_again(client, collector, source, database, clock):
    RunStore(database).start(source.name, FIRST, DEFAULT_HOME_TYPES, clock())
    client.post("/api/searches", json={"name": "A", "regions": [{"name": "One", "postcodes": ["8000"]}]})
    collector.wait(5)
    [area] = client.get("/api/collection").json()["areas"]
    assert (area["failed"], area["last_complete"] is not None) == (False, True)


def test_a_fault_ends_the_collection_with_a_message(client, collector, source, caplog):
    source.homes = [RuntimeError("a bug")]
    client.post("/api/searches", json={"name": "A", "regions": REGIONS})
    collector.wait(5)
    state = client.get("/api/collection").json()
    assert (state["is_running"], state["waiting"]) == (False, 0)
    assert "RuntimeError" in state["problem"]["values"]


def test_an_agent_that_blocks_gets_no_more_requests_until_the_user_asks(database, source, clock):
    source.homes = [listing(1, seller="chain")]
    agent = FakeAgent(home_1=SourceBlocked("answered 403"))
    collector = Collector(
        database, Sources({source.name: lambda: source}, {agent.name: lambda: agent}), clock
    )
    assert collector.source_names == ["fake"]
    for area in (FIRST, SECOND):
        collector.collect_new({area: DEFAULT_HOME_TYPES})
        collector.wait(5)
    results = RunStore(database).results()
    for area in (FIRST, SECOND):
        result = results[("fake", area)]
        assert result.complete
        [(warning)] = result.message
        assert (warning.kind, warning.site) == (WarningKind.SITE_DOWN, "chain")
        assert "answered 403" in warning.note.values
    assert len(agent.asked) == 1
    collector.collect_all({FIRST: DEFAULT_HOME_TYPES})
    collector.wait(5)
    assert len(agent.asked) == 2


class BrokenRegister:
    name, credit = "broken", "invented"

    def __init__(self, *answers):
        self.answers = list(answers)

    def lookup(self, questions):
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return [answer for _ in questions]


def test_homes_are_looked_up_after_a_collection_and_at_the_next_start(database, source, clock, tmp_path):
    register = BrokenRegister(Unavailable("The key has expired."), RuntimeError("secret"), NotFound())
    collector = Collector(
        database, Sources({source.name: lambda: source}), clock, Registers(register, InventedBorders())
    )
    api = create_api(
        database,
        Settings(),
        collector,
        MapStore(tmp_path / "map"),
        InventedRoads(),
        Services(InventedRegister(), InventedPostcodes(), {"datafordeler": InventedKey()}),
        InventedSignIns(),
        tmp_path / "no-page",
    )
    client = TestClient(api, base_url="http://localhost:8765")
    collector.collect_all({FIRST: DEFAULT_HOME_TYPES})
    collector.wait(5)
    # The homes are there, although nobody could look them up.
    assert len(HomeStore(database).all()) == 2
    assert client.get("/api/collection").json()["register_problem"] == {
        "key": "raw",
        "values": ["The key has expired."],
    }
    collector.collect_due({FIRST: DEFAULT_HOME_TYPES})
    collector.wait(5)
    assert not collector.is_running
    assert in_english(collector.register_problem or unkeyed("")).endswith("because of a fault: RuntimeError")
    collector.collect_due({FIRST: DEFAULT_HOME_TYPES})
    collector.wait(5)
    assert collector.register_problem is None
    assert all(home.address_lookup for home in HomeStore(database).all())
    assert source.areas == [str(FIRST)]


def test_places_are_checked_after_the_collection_and_the_page_can_follow_it(database, source, clock):
    SearchStore(database).add(Search(name="A", regions=[Region(name="A", postcodes=[FIRST.code])]))
    seen = []

    class Places:
        name, credit = "places", "invented"

        def lookup(self, questions):
            seen.append((background.activity, background.checking))
            return [Unavailable("The map is down.")]

    checks = [SiteCheck("water", Places(), timedelta(days=7))]
    registers = Registers(InventedRegister(), InventedBorders(), checks)
    background = Collector(database, Sources({source.name: lambda: source}), clock, registers)
    background.collect_all({FIRST: DEFAULT_HOME_TYPES})
    background.wait(5)
    assert seen
    assert seen[0] == (None, Checking(0, len(seen)))
    assert background.checking is None
    assert in_english(background.register_problem or unkeyed("")) == "The map is down."


def test_a_new_collection_interrupts_the_questions_about_places(database, source, clock):
    SearchStore(database).add(Search(name="A", regions=[Region(name="A", postcodes=[FIRST.code])]))
    rounds = []

    class Places:
        name, credit = "places", "invented"

        def lookup(self, questions):
            rounds.append(len(source.areas))
            if len(rounds) == 1:
                background.collect_all({FIRST: DEFAULT_HOME_TYPES})
            return [NotFound()]

    checks = [SiteCheck("water", Places(), timedelta(days=7))]
    registers = Registers(InventedRegister(), InventedBorders(), checks)
    background = Collector(database, Sources({source.name: lambda: source}), clock, registers)
    background.collect_all({FIRST: DEFAULT_HOME_TYPES})
    background.wait(5)
    # The second home waited for the second collection.
    assert rounds == [1, 2]
