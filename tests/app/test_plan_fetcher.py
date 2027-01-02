from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from tests.app.fake_harness import FakeSignIns

from boligradar.app.collecting.collector import Collector
from boligradar.app.collecting.source_list import Sources
from boligradar.app.demo.demo import (
    InventedKey,
    InventedPlans,
    InventedPostcodes,
    InventedRegister,
    InventedRoads,
)
from boligradar.app.demo.demo_model import InventedModel, InventedSignIns
from boligradar.app.demo.demo_pdf import pdf
from boligradar.app.judging.assess import Assessor
from boligradar.app.judging.travel_desk import TravelDesk
from boligradar.app.reading.document_desk import DocumentDesk
from boligradar.app.reading.model_desk import ModelDesk
from boligradar.app.reading.plan_fetcher import PlanFetcher
from boligradar.app.storage.assessment_store import AssessmentStore
from boligradar.app.storage.choice_store import ChoiceStore
from boligradar.app.storage.document_files import DocumentFiles
from boligradar.app.storage.document_store import DocumentStore
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.map_store import MapStore
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.app.storage.settings import Settings
from boligradar.app.web.api import Services, create_api
from boligradar.app.work import AFTER_COLLECTING, Queue
from boligradar.model import (
    Checked,
    DocumentKind,
    LocalPlan,
    Plans,
    Surroundings,
    TextKey,
    in_english,
    sentence,
)
from boligradar.search.search import Limit, Op, Search
from boligradar.sources.base import FileRefused, SourceBlocked, SourceUnavailable
from boligradar.sources.local_plans import SITE

CHEAP = Limit(field="price", op=Op.AT_MOST, value=Decimal(2_500_000))
A, B = f"{SITE}/a.pdf", f"{SITE}/b.pdf"
PLAN = pdf("§ 7.2 Tage skal belægges med røde tegl.")


class Homes(HomeStore):
    """The homes, with the plans that the test gives them."""

    def __init__(self, database):
        super().__init__(database)
        self.plans: dict[int, list[str]] = {}

    def all(self):
        return [self._with_plans(one) for one in super().all()]

    def get(self, home_id):
        home = super().get(home_id)
        return home and self._with_plans(home)

    def _with_plans(self, home):
        adopted = tuple(
            LocalPlan(
                number=url[-5], name="Boliger", use="Boligområde", since=date(2000, 1, 1), until=None, url=url
            )
            for url in self.plans.get(home.id, ())
        )
        found = Plans(adopted=adopted, proposed=(), nearby=(), near=500)
        surroundings = Surroundings(plans=Checked(looked_up=now(), found=found))
        return home.model_copy(update={"surroundings": surroundings})


class Setup:
    def __init__(self, database, save):
        self.database, self.time = database, now()
        self.homes, self.searches = Homes(database), SearchStore(database)
        self.homes.plans = {1: [A], 2: [A], 3: [B]}
        for number, price in enumerate([2_000_000, 1_000_000, 3_000_000], start=1):
            save(number, price=price)
        self.answers, self.asked, self.waits = {}, [], []
        self.is_collecting = False
        self.folder = database.folder
        self.documents = DocumentDesk(
            self.homes,
            DocumentStore(database),
            DocumentFiles(database.folder / "documents"),
            ModelDesk(database, FakeSignIns(InventedModel())),
        )
        self.fetcher = self.new_fetcher()
        self.searches.add(Search(name="A", must=(CHEAP,)))

    def new_fetcher(self, *, is_on=True):
        assessor = Assessor(
            Settings(),
            AssessmentStore(self.database),
            self.homes,
            self.searches,
            TravelDesk(InventedRoads()),
            ChoiceStore(self.database),
            OwnQuestionStore(self.database),
        )
        return PlanFetcher(
            self.database,
            self.homes,
            self.searches,
            assessor,
            self.documents,
            self.client,
            lambda: self.is_collecting,
            is_on=is_on,
            clock=lambda: self.time,
        )

    def client(self, sleep):
        self.sleep = sleep
        return self

    def fetch(self, url):
        self.asked.append(url)
        answer = self.answers.get(url, PLAN)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def names(self, home_id):
        return [(one.name, one.url) for one in self.homes.get(home_id).documents]


@pytest.fixture
def setup(database, save):
    return Setup(database, save)


def test_it_asks_for_nothing_until_the_user_switches_it_on(setup):
    fetcher = setup.new_fetcher(is_on=False)
    fetcher.start()
    fetcher.work()
    assert setup.asked == []


def test_homes_that_fit_share_one_document(setup):
    setup.fetcher.work()
    assert setup.asked == [A]  # The third home is too expensive.
    assert setup.names(1) == setup.names(2) == [("a Boliger", A)]
    assert setup.names(3) == []
    files = [setup.folder / "documents" / f"{number}.pdf" for number in (1, 2)]
    assert files[0].samefile(files[1])
    state = setup.fetcher.progress()
    assert (state.waiting, state.fetched, state.without_text, state.is_fetching) == (0, 1, 0, False)


def test_a_home_that_comes_later_gets_the_document_without_a_request(setup, save):
    setup.fetcher.work()
    save(4, price=1_500_000)
    setup.homes.plans[4] = [A]
    setup.new_fetcher().work()
    assert setup.asked == [A]
    assert setup.names(4) == [("a Boliger", A)]


def test_an_older_database_does_not_mix_up_the_files(setup):
    setup.fetcher.work()
    with setup.database.connect() as db:  # as after `restore`
        db.execute("DELETE FROM plan_files")
        db.execute("DELETE FROM plan_deliveries")
    setup.homes.plans = {1: [B]}
    setup.answers[B] = pdf("Another plan")
    setup.new_fetcher().work()
    files = {file.read_bytes() for file in (setup.folder / "local-plans").iterdir()}
    assert files == {PLAN, setup.answers[B]}


def test_a_file_that_is_gone_is_fetched_again(setup, save):
    setup.fetcher.work()
    for file in (setup.folder / "local-plans").iterdir():  # They are in no backup.
        file.unlink()
    save(4, price=1_500_000)
    setup.homes.plans[4] = [A]
    setup.new_fetcher().work()
    assert setup.asked == [A, A]
    assert setup.names(4) == [("a Boliger", A)]


def test_no_model_gets_the_plan(setup):
    setup.fetcher.work()
    [document] = setup.homes.get(1).documents
    assert document.reading is None
    assert not setup.documents.progress(document.id).is_reading


def test_a_file_of_the_user_stays_and_comes_first(setup):
    setup.fetcher.work()
    setup.documents.add(1, DocumentKind.PLAN, "mine.pdf", PLAN)
    setup.fetcher.work()
    assert [name for name, _ in setup.names(1)] == ["mine.pdf", "a Boliger"]


def test_a_plan_that_the_user_removed_does_not_come_back(setup):
    setup.fetcher.work()
    setup.documents.delete(setup.homes.get(1).documents[0].id)
    setup.fetcher.work()
    assert setup.names(1) == []
    assert setup.names(2) == [("a Boliger", A)]
    assert setup.asked == [A]


def test_a_new_link_replaces_the_old_document(setup):
    setup.fetcher.work()
    setup.documents.add(1, DocumentKind.PLAN, "mine.pdf", PLAN)
    setup.homes.plans[1] = [B]
    setup.fetcher.work()
    assert setup.asked == [A, B]
    assert setup.names(1) == [("mine.pdf", None), ("b Boliger", B)]
    assert setup.names(2) == [("a Boliger", A)]


def test_it_never_opens_a_link_to_another_site(setup):
    setup.homes.plans = {1: ["https://example.com/a.pdf"], 2: ["http://dokument.plandata.dk/a.pdf"]}
    setup.fetcher.work()
    assert setup.asked == []


@pytest.mark.parametrize("answer", [FileRefused("It is too large"), b"<html>no file</html>"])
def test_a_bad_file_does_not_block_the_others_and_is_not_asked_again(setup, answer):
    setup.homes.plans[2] = [B]
    setup.answers[A] = answer
    setup.fetcher.work()
    setup.fetcher.work()
    assert sorted(setup.asked) == [A, B]
    [failed] = setup.fetcher.progress().failed
    assert failed.url == A
    assert setup.names(1) == []
    del setup.answers[A]
    setup.fetcher.resume()
    setup.fetcher.work()
    assert setup.names(1) == [("a Boliger", A)]


def test_a_refusal_stops_everything_until_the_user_asks(setup):
    setup.homes.plans[2] = [B]
    setup.answers = dict.fromkeys((A, B), SourceBlocked("The site answered 403"))
    setup.fetcher.work()
    setup.time += timedelta(days=1)
    setup.fetcher.work()
    assert len(setup.asked) == 1
    state = setup.fetcher.progress()
    assert (in_english(state.problem), state.waiting) == ("The site answered 403", 2)
    setup.answers = {}
    setup.fetcher.resume()
    setup.fetcher.work()
    assert len(setup.asked) == 3
    assert setup.fetcher.progress().problem is None


def test_a_site_that_is_down_gets_an_hour_of_rest(setup):
    setup.answers[A] = SourceUnavailable("It answered 500")
    setup.fetcher.work()
    setup.fetcher.work()
    assert setup.asked == [A]
    setup.answers, setup.time = {}, setup.time + timedelta(hours=1)
    setup.fetcher.work()
    assert setup.names(1)


def test_it_waits_while_homes_are_collected(setup):
    setup.is_collecting = True
    setup.fetcher.work()
    assert (setup.asked, setup.fetcher.progress().waiting) == ([], 1)
    setup.is_collecting = False
    setup.fetcher.work()
    assert setup.asked == [A]


def test_the_user_can_stop_it_in_a_pause(setup):
    setup.homes.plans[2] = [B]

    def stop_then_wait(url):
        setup.asked.append(url)
        setup.fetcher.stop()
        setup.sleep(60)  # It would take a minute if the stop did not end it.

    setup.fetch = stop_then_wait
    setup.fetcher.work()
    state = setup.fetcher.progress()
    assert (state.is_stopped, state.is_fetching, state.waiting) == (True, False, 2)
    setup.fetcher.work()
    assert len(setup.asked) == 1


def test_it_keeps_its_distance_after_a_new_start_of_the_program(setup, monkeypatch):
    setup.fetcher.work()
    setup.homes.plans[1] = [B]
    fetcher = setup.new_fetcher()
    waits: list[float] = []
    monkeypatch.setattr(fetcher, "_sleep", waits.append)
    setup.time += timedelta(seconds=4)
    fetcher.work()
    assert waits == [7]


def test_scans_are_counted(setup):
    setup.answers[A] = pdf("")
    setup.fetcher.work()
    assert setup.fetcher.progress().without_text == 1


def test_the_page_can_follow_stop_and_go_on(database, tmp_path):
    api = create_api(
        database,
        Settings(),
        Collector(database, Sources({})),
        MapStore(tmp_path / "map"),
        InventedRoads(),
        Services(
            InventedRegister(),
            InventedPostcodes(),
            {"datafordeler": InventedKey()},
            plan_client=InventedPlans,
        ),
        InventedSignIns(),
        tmp_path / "no-page",
    )
    client = TestClient(api, base_url="http://localhost:8765")
    assert client.get("/api/local-plans").json() == {
        "is_on": False,
        "waiting": 0,
        "is_fetching": False,
        "is_stopped": False,
        "problem": None,
        "fetched": 0,
        "without_text": 0,
        "failed": [],
    }
    assert client.delete("/api/local-plans").json()["is_stopped"]
    assert not client.post("/api/local-plans").json()["is_stopped"]


def test_the_waiting_files_have_a_reason(setup):
    setup.is_collecting = True
    setup.fetcher.work()
    assert setup.fetcher.queue() == Queue(1, AFTER_COLLECTING)
    setup.fetcher.stop()
    assert setup.fetcher.queue() == Queue(1, sentence(TextKey.REASON_STOPPED))
