from datetime import timedelta
from decimal import Decimal

import pytest
from tests.app.fake_harness import FakeHarness, FakeSignIns
from tests.app.fake_photos import photo_desk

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
from boligradar.app.storage.reading_store import ReadingStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.app.storage.settings import Settings
from boligradar.app.work import AFTER_COLLECTING, Queue
from boligradar.extraction.harness import Fault, HarnessError
from boligradar.facts import own_fact
from boligradar.model import TextKey, sentence, unkeyed
from boligradar.search.search import Limit, Op, Search, Wish

CHEAP = Limit(field="price", op=Op.AT_MOST, value=Decimal(2_500_000))


class Setup:
    def __init__(self, database, save, limit=50):
        self.database, self.time = database, now()
        self.homes, self.searches, self.harness = HomeStore(database), SearchStore(database), FakeHarness()
        self.readings, self.home_readings = ReadingStore(database), HomeReadingStore(database)
        self.model = ModelDesk(database, FakeSignIns(self.harness), self.clock)
        self.model.switch_on(self.model.account())
        self.questions = OwnQuestionStore(database)
        photos = photo_desk(database, clock=self.clock)
        self.desk = ReadingDesk(
            self.homes, self.home_readings, self.questions, self.model, photos, self.clock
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
    assert client.get("/api/readings").json() == {"waiting": 0, "read_today": 0, "limit": 50, "per_day": 50}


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
    setup.auto.per_day = 0
    assert setup.auto.queue() == Queue(2, sentence(TextKey.REASON_DAY_LIMIT_HOMES, "0"))
    setup.is_collecting = True
    assert setup.auto.queue() == Queue(2, AFTER_COLLECTING)
    setup.model.switch_off()
    assert setup.auto.queue() == Queue()
