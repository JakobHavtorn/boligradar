import threading
import time
from collections.abc import Callable
from datetime import timedelta
from decimal import Decimal
from urllib.parse import urlsplit

import pytest
from tests.app.fake_harness import FakeHarness, FakeSignIns
from tests.app.fake_photos import PhotoSite, image, photo_desk

from boligradar.app.demo.demo import InventedRoads
from boligradar.app.demo.demo_model import read_invented_home
from boligradar.app.judging.assess import Assessor
from boligradar.app.judging.travel_desk import TravelDesk
from boligradar.app.reading.auto_reader import AutoReader
from boligradar.app.reading.model_desk import ModelDesk
from boligradar.app.reading.reading_desk import ReadingDesk
from boligradar.app.storage.assessment_store import AssessmentStore
from boligradar.app.storage.choice_store import ChoiceStore
from boligradar.app.storage.home_reading_store import HomeReadingStore
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.photo_store import save_photos
from boligradar.app.storage.reading_store import ReadingStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.app.storage.settings import Settings
from boligradar.app.work import AFTER_COLLECTING, Queue
from boligradar.extraction.harness import Fault, HarnessError, Question, Report
from boligradar.facts import own_fact
from boligradar.model import Photo, TextKey, sentence, unkeyed
from boligradar.search.search import Limit, Op, Search, Wish

CHEAP = Limit(field="price", op=Op.AT_MOST, value=Decimal(2_500_000))


class Setup:
    def __init__(self, database, save, limit=50, at_once=1, site=None):
        self.database, self.time = database, now()
        self.homes, self.searches, self.harness = HomeStore(database), SearchStore(database), FakeHarness()
        self.readings, self.home_readings = ReadingStore(database), HomeReadingStore(database)
        self.model = ModelDesk(database, FakeSignIns(self.harness), self.clock)
        self.model.switch_on(self.model.account())
        self.questions = OwnQuestionStore(database)
        self.site = site or PhotoSite()
        photos = photo_desk(database, self.site, clock=self.clock)
        self.desk = ReadingDesk(
            self.homes,
            self.home_readings,
            self.questions,
            self.model,
            photos,
            self.clock,
            at_once=at_once,
        )
        assessor = Assessor(
            Settings(),
            AssessmentStore(database),
            self.homes,
            self.searches,
            TravelDesk(InventedRoads()),
            ChoiceStore(database),
            self.questions,
        )
        self.is_collecting = False
        self.auto = AutoReader(
            self.homes,
            self.searches,
            assessor,
            self.readings,
            self.home_readings,
            photos,
            self.questions,
            self.model,
            self.desk,
            lambda: self.is_collecting,
            limit,
            self.clock,
        )
        for number, price in enumerate([2_000_000, 1_000_000, 3_000_000], start=1):
            save(number, price=price)
            self.write(number, f"Hjem {number}.")
        self.harness.answers = [read_invented_home] * 20

    def clock(self):
        return self.time

    def write(self, number, text):
        with self.database.connect() as db:
            db.execute("UPDATE listings SET text = ? WHERE home_id = ?", (text, number))

    def search(self, **changes):
        cheaper = Wish(field="price", ideal=Decimal(0), worst=Decimal(4_000_000))
        search = Search(name="A", must=(CHEAP,), wishes=(cheaper,))
        return self.searches.add(search.model_copy(update=changes))

    def work(self):
        self.auto.wake()
        self.desk.wait(10)
        return self.read

    @property
    def read(self):
        """The homes that the model got, in order."""
        return [int(one.prompt.split("Hjem ")[1][0]) for one in self.harness.questions]


@pytest.fixture
def setup(database, save):
    return Setup(database, save)


def test_it_leaves_out_the_homes_of_a_search_that_does_not_want_it(setup):
    setup.search(reads_texts=False)
    assert setup.work() == []


def test_it_reads_the_homes_that_fit_and_the_best_chance_first(setup):
    setup.search()
    assert setup.work() == [2, 1]
    assert setup.work() == [2, 1]


def test_a_changed_text_waits_again(setup):
    key = setup.search()
    setup.work()
    setup.write(1, "Hjem 1 har nyt tag.")
    assert setup.auto.unread(key, setup.searches.get(key)) == ([1], [])
    assert setup.work() == [2, 1, 1]


def test_it_stops_at_the_limit_of_the_day_and_goes_on_the_next(database, save):
    setup = Setup(database, save, limit=1)
    setup.search()
    assert setup.work() == [2]
    setup.time += timedelta(days=1)
    assert setup.work() == [2, 1]


def test_the_user_allows_as_many_again_for_one_day(database, save):
    setup = Setup(database, save, limit=1)
    setup.search(must=())
    assert setup.work() == [2]
    setup.auto.allow_more()
    setup.auto.allow_more()  # a second press before the limit adds nothing
    assert setup.auto.limit == 2
    assert setup.work() == [2, 1]
    setup.time += timedelta(days=1)
    assert setup.auto.limit == 1


def test_the_page_chooses_how_many_homes_the_model_reads_each_day(database, save):
    setup = Setup(database, save, limit=1)
    setup.search(must=())
    setup.auto.choose_per_day(0)
    assert setup.auto.limit == 0
    assert setup.auto.queue() == Queue(3, sentence(TextKey.REASON_DAY_LIMIT_HOMES, "0"))
    setup.auto.choose_per_day(2)
    assert setup.work() == [2, 1]  # The desk reads on at once, up to the new number.
    assert ReadingStore(database).chosen_per_day() == 2  # The choice stays for the next start.


def test_the_best_scores_of_all_searches_come_first(setup):
    setup.search(wishes=())  # its homes have no score
    dear = Wish(field="price", ideal=Decimal(3_000_000), worst=Decimal(0))
    setup.search(must=(), wishes=(dear,))
    assert setup.work() == [3, 1, 2]


def test_it_waits_for_a_collection(setup):
    setup.search()
    setup.is_collecting = True
    assert setup.work() == []


def test_it_pauses_at_the_limit_of_the_subscription(setup):
    until = setup.time + timedelta(hours=2)
    setup.harness.answers.insert(0, HarnessError(Fault.LIMIT_REACHED, "The limit is reached.", until))
    setup.search()
    assert setup.work() == [2]
    assert setup.auto.pause == (until, unkeyed("The limit is reached."))
    assert setup.work() == [2]
    setup.time = until
    assert setup.work() == [2, 2, 1]


def test_a_home_that_fails_does_not_stop_the_others(setup):
    setup.harness.answers.insert(0, HarnessError(Fault.BAD_REPLY, "Bad."))
    key = setup.search()
    assert setup.work() == [2, 1]
    assert setup.work() == [2, 1]
    assert setup.auto.unread(key, setup.searches.get(key)) == ([], [2])
    setup.auto.resume()
    setup.desk.wait(10)
    assert setup.read == [2, 1, 2]


def test_a_home_that_failed_waits_again_with_a_new_text(setup):
    setup.harness.answers.insert(0, HarnessError(Fault.BAD_REPLY, "Bad."))
    setup.search()
    setup.work()
    setup.write(2, "Hjem 2 har nyt tag.")
    assert setup.work() == [2, 1, 2]


def test_a_fault_that_nobody_explains_pauses_and_lets_the_others_go_first(setup):
    setup.harness.answers.insert(0, HarnessError(Fault.FAILED, "It failed."))
    setup.search()
    assert setup.work() == [2]
    assert setup.auto.pause
    setup.time += timedelta(hours=2)
    assert setup.work() == [2, 1]


def test_a_home_that_the_user_stops_does_not_start_again(setup):
    def stopped(question, report):
        setup.desk.stop(2)
        report(None)

    setup.harness.answers.insert(0, stopped)
    key = setup.search()
    assert setup.work() == [2, 1]
    assert setup.auto.pause is None
    assert setup.desk.progress(2).problem is None
    assert setup.auto.unread(key, setup.searches.get(key)) == ([], [2])


def test_the_page_sees_how_many_homes_wait(client, save, database):
    save(1)
    with database.connect() as db:
        db.execute("UPDATE listings SET text = 'Der er et bryggers.'")
    search_id = client.post("/api/searches", json={"name": "A"}).json()["id"]
    view = client.get(f"/api/searches/{search_id}/readings").json()
    assert (view["waiting"], view["read_today"], view["limit"], view["problem"]) == (1, 0, 50, None)
    assert client.get("/api/searches/9/readings").status_code == 404
    # The model is off, so no home waits for it.
    expected = {"waiting": 0, "read_today": 0, "limit": 50, "per_day": 50, "at_once": 3}
    assert client.get("/api/readings").json() == expected


def test_the_page_sets_how_many_homes_the_model_reads_each_day(client, database):
    assert client.get("/api/readings/per-day").json() == {
        "per_day": 50
    }  # the setting, until the page chooses
    assert client.put("/api/readings/per-day", json={"per_day": 80}).json() == {"per_day": 80}
    assert client.get("/api/readings").json()["limit"] == 80  # the new cap counts at once
    assert ReadingStore(database).chosen_per_day() == 80  # and it stays for the next start
    for homes in (-1, 2001):
        assert client.put("/api/readings/per-day", json={"per_day": homes}).status_code == 422
    assert client.get("/api/readings/per-day").json() == {"per_day": 80}


def test_a_new_question_of_the_household_reads_the_homes_again(database, save):
    setup = Setup(database, save)
    setup.search()
    before = len(setup.work())
    setup.questions.add(own_fact("Bike", "Is there room for a cargo bike?"), now())
    assert len(setup.work()) == 2 * before
    assert len(setup.work()) == 2 * before  # All are up to date.


def test_the_waiting_homes_count_once_and_have_a_reason(setup):
    for _ in range(2):
        setup.search()
    assert setup.auto.queue() == Queue(2)
    setup.readings.choose_per_day(0)
    assert setup.auto.queue() == Queue(2, sentence(TextKey.REASON_DAY_LIMIT_HOMES, "0"))
    setup.is_collecting = True
    assert setup.auto.queue() == Queue(2, AFTER_COLLECTING)
    setup.model.switch_off()
    assert setup.auto.queue() == Queue()


def photo(site: str, name: str) -> Photo:
    """A photo of an invented site, which the agent's page shows."""
    return Photo(url=f"https://{site}/{name}", caption=f"Foto {name}")


def give(database, home_id: int, *photos: Photo) -> None:
    """The agent's page of this home shows these photos, in this order."""
    with database.connect() as db:
        listing = db.execute("SELECT id FROM listings WHERE home_id = ?", (home_id,)).fetchone()
        save_photos(db, listing["id"], photos)


type Answer = Callable[[Question, Report], object]


def answer_of(number: int, behaviour: Answer) -> Answer:
    """An answer of the invented model that serves one home, whichever worker asks for it.

    The pool asks about several homes at the same time, so the order of the answers says nothing about
    the home. The text of the home does.
    """

    def answer(question: Question, report: Report) -> object:
        assert f"Hjem {number}." in question.prompt
        return behaviour(question, report)

    return answer


class CountingSite:
    """Serves every site and counts the downloads of each site that run at the same time.

    Each download takes a moment, so a download of a second home of the same site would have to run
    beside the first one. `made` names the client that the tool asked for, once per site per day.
    """

    def __init__(self, hold: float) -> None:
        self.hold = hold
        self.guard: threading.Lock = threading.Lock()
        self.made: list[str] = []
        self.running: dict[str, int] = {}
        self.most: dict[str, int] = {}

    def __call__(self, site: str) -> "CountingSite":
        with self.guard:
            self.made.append(site)
        return self

    def download(self, url: str) -> bytes:
        site = urlsplit(url).netloc
        with self.guard:
            now = self.running.get(site, 0) + 1
            self.running[site] = now
            self.most[site] = max(self.most.get(site, 0), now)
        time.sleep(self.hold)
        with self.guard:
            self.running[site] -= 1
        return image()


class MeetingSites:
    """Serves two invented sites. A download of one waits until a download of the other runs beside it.

    `met` says for each site whether the two downloads really ran at the same time.
    """

    def __init__(self, sites: tuple[str, str]) -> None:
        self.started = {site: threading.Event() for site in sites}
        self.met: dict[str, bool] = {}

    def __call__(self, _: str) -> "MeetingSites":
        return self

    def download(self, url: str) -> bytes:
        site = urlsplit(url).netloc
        self.started[site].set()
        other = next(one for one in self.started if one != site)
        self.met[site] = self.started[other].wait(5)
        return image()


def test_two_homes_of_one_source_never_fetch_photos_at_the_same_time(database, save):
    setup = Setup(database, save, at_once=2, site=CountingSite(0.1))
    give(setup.database, 1, *(photo("one.example", str(number)) for number in (1, 2, 3)))
    give(setup.database, 2, *(photo("one.example", str(number)) for number in (4, 5, 6)))
    setup.search()
    assert sorted(setup.work()) == [1, 2]
    # The site served one home after the other: no two downloads of the same site ran at once.
    assert setup.site.most == {"one.example": 1}


def test_two_homes_of_two_sources_fetch_photos_at_the_same_time(database, save):
    setup = Setup(database, save, at_once=2, site=MeetingSites(("one.example", "two.example")))
    give(setup.database, 1, photo("one.example", "1"))
    give(setup.database, 2, photo("two.example", "2"))
    setup.search()
    assert sorted(setup.work()) == [1, 2]
    assert setup.site.met == {"one.example": True, "two.example": True}


def test_the_photos_of_one_home_download_while_the_model_reads_another(database, save):
    model_runs, photos_came = threading.Event(), threading.Event()

    class Site:
        """Serves one site. The photo of home 1 waits until the model reads home 2."""

        def __call__(self, _: str) -> "Site":
            return self

        def download(self, url: str) -> bytes:
            if url.endswith("of-home-1"):
                assert model_runs.wait(5)
                photos_came.set()
            return image()

    setup = Setup(database, save, at_once=2, site=Site())
    give(setup.database, 1, photo("one.example", "of-home-1"))
    give(setup.database, 2, photo("one.example", "of-home-2"))

    def waits_for_photos(question: Question, report: Report) -> object:
        model_runs.set()
        assert photos_came.wait(5)  # The photos of the other home download during this model call.
        return read_invented_home(question, report)

    setup.harness.answers = [answer_of(2, waits_for_photos), answer_of(1, read_invented_home)]
    setup.search()
    setup.auto.wake()
    assert model_runs.wait(5)
    assert photos_came.wait(5)
    setup.desk.wait(10)
    assert setup.read == [2, 1]
    assert [setup.home_readings.last(number) is not None for number in (1, 2)] == [True, True]


def test_a_home_that_fails_does_not_block_the_others_that_read_beside_it(database, save):
    met: dict[str, bool] = {}
    failing_runs, other_read = threading.Event(), threading.Event()

    def fails_beside(question: Question, report: Report) -> object:
        failing_runs.set()
        met["failing"] = other_read.wait(5)  # The other home read beside this one.
        raise HarnessError(Fault.BAD_REPLY, "Bad.")

    def reads_beside(question: Question, report: Report) -> object:
        met["reading"] = failing_runs.wait(5)  # The failing home ran beside this one.
        other_read.set()
        return read_invented_home(question, report)

    setup = Setup(database, save, at_once=2)
    setup.harness.answers = [
        answer_of(2, fails_beside),
        answer_of(1, reads_beside),
        answer_of(3, read_invented_home),
    ]
    setup.search(must=())
    assert sorted(setup.work()) == [1, 2, 3]
    assert met == {"failing": True, "reading": True}
    assert setup.desk.progress(2).problem is not None
    assert setup.desk.progress(1).problem is None
    assert setup.desk.progress(3).problem is None


def test_a_source_keeps_its_client_across_homes_so_its_pause_counts(database, save):
    setup = Setup(database, save, site=CountingSite(0))  # one home at a time
    give(setup.database, 1, photo("one.example", "1"))
    give(setup.database, 2, photo("one.example", "2"))
    setup.search()
    assert setup.work() == [2, 1]
    # One client for both homes, so its count of requests, and so the pause, spans both.
    assert setup.site.made == ["https://one.example"]


def test_the_page_chooses_how_many_homes_the_model_reads_at_the_same_time(client, database, save):
    save(1)
    view = client.get("/api/readings").json()
    assert view["at_once"] == 3  # the number of the settings
    assert client.put("/api/readings/at-once", json={"homes": 0}).status_code == 422
    assert client.put("/api/readings/at-once", json={"homes": 11}).status_code == 422
    assert client.put("/api/readings/at-once", json={"homes": 2}).status_code == 204
    assert client.get("/api/readings").json()["at_once"] == 2
    assert client.put("/api/readings/at-once", json={"homes": 5}).status_code == 204
    assert client.get("/api/readings").json()["at_once"] == 5
