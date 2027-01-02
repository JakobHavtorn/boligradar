from datetime import UTC, date, datetime, timedelta

import pytest
from tests.app.fake_harness import FakeHarness, FakeSignIns

from boligradar.app.demo.demo_pdf import pdf
from boligradar.app.reading.document_desk import DocumentDesk
from boligradar.app.reading.document_reader import DocumentReader
from boligradar.app.reading.model_desk import ModelDesk
from boligradar.app.storage.document_files import DocumentFiles
from boligradar.app.storage.document_store import DocumentStore
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.work import Queue
from boligradar.extraction.harness import Fault, HarnessError
from boligradar.model import (
    Checked,
    DocumentKind,
    LocalPlan,
    PlanRules,
    Plans,
    Surroundings,
    in_english,
    unkeyed,
)

PLAN = pdf("§ 7.2 Tage skal belægges med røde tegl i hele området.")
NOTHING: dict[str, list[object]] = {"findings": []}


class Homes(HomeStore):
    """The homes, with the part of the plan that the test gives them."""

    def __init__(self, database):
        super().__init__(database)
        self.parts: dict[int, str] = {}

    def all(self):
        return [self._in_part(one) for one in super().all()]

    def get(self, home_id):
        home = super().get(home_id)
        return home and self._in_part(home)

    def _in_part(self, home):
        rules = PlanRules(share=None, floors=None, height=None, zone=None, part=self.parts.get(home.id, "A"))
        plan = LocalPlan(
            number="1", name="1", use="Bolig", since=date(2000, 1, 1), until=None, url=None, rules=rules
        )
        found = Plans(adopted=(plan,), proposed=(), nearby=(), near=500)
        surroundings = Surroundings(plans=Checked(looked_up=now(), found=found))
        return home.model_copy(update={"surroundings": surroundings})


class Setup:
    def __init__(self, database):
        self.homes, self.harness = Homes(database), FakeHarness()
        self.model = ModelDesk(database, FakeSignIns(self.harness))
        self.model.switch_on(self.model.account())
        self.desk = DocumentDesk(
            self.homes, DocumentStore(database), DocumentFiles(database.folder / "documents"), self.model
        )
        self.database, self.time = database, now()
        self.reader = self.new_reader()

    def new_reader(self, limit=50):
        return DocumentReader(self.database, self.homes, self.desk, self.model, limit, lambda: self.time)

    def add(self, home_id, url="a", kind=DocumentKind.PLAN):
        return self.desk.add(home_id, kind, "plan", PLAN, url)

    def work(self, *answers):
        """How many questions the model got."""
        self.harness.answers, before = list(answers), len(self.harness.questions)
        self.reader.work()
        return len(self.harness.questions) - before

    def is_read(self, home_id):
        return [one.reading is not None for one in self.homes.get(home_id).documents]


@pytest.fixture
def setup(database, save):
    for number in (1, 2, 3):
        save(number)
    return Setup(database)


def test_homes_with_the_same_plan_and_rules_share_a_reading(setup):
    setup.homes.parts = {3: "B"}
    for home_id in (1, 2, 3):
        setup.add(home_id)
    assert setup.work(NOTHING, NOTHING) == 2
    assert [setup.is_read(one) for one in (1, 2, 3)] == [[True]] * 3
    assert setup.work() == 0
    setup.homes.parts = {}  # The register has another part for this home now, and we know that reading.
    assert setup.work() == 0
    setup.homes.parts = {1: "C"}
    assert setup.work(NOTHING) == 1


@pytest.mark.parametrize("kind", DocumentKind)
def test_each_kind_of_document_goes_out_as_text_only(setup, kind):
    page = "§ 7.2 Tage skal belægges med røde tegl i hele området."
    setup.desk.add(1, kind, "own", pdf("", page))
    assert setup.work(NOTHING) == 1
    assert setup.harness.questions[0].pictures == ()
    assert setup.is_read(1) == [True]
    assert setup.work() == 0


def test_the_files_of_the_user_come_first_and_have_no_limit(setup):
    setup.reader = setup.new_reader(limit=0)
    setup.add(1)
    setup.add(2, None, DocumentKind.CONDITION)
    setup.add(3, None, DocumentKind.ENERGY)
    assert setup.work(NOTHING, NOTHING) == 2
    assert [setup.is_read(one) for one in (1, 2, 3)] == [[False], [True], [True]]


def test_a_reading_with_pictures_stays(setup):
    document = setup.add(1)
    setup.harness.answers = [NOTHING]
    setup.desk.read(document, has_pictures=True)
    setup.desk.wait(20)
    setup.homes.parts = {1: "C"}
    assert setup.work() == 0


def test_nothing_goes_out_while_the_model_is_off(setup):
    setup.add(1)
    setup.model.switch_off()
    assert setup.work() == 0
    setup.model.switch_on(setup.model.account())
    assert setup.work(NOTHING) == 1


def test_the_limit_of_a_day_counts_a_shared_reading_once(setup):
    setup.reader = setup.new_reader(limit=1)
    setup.add(1)
    setup.add(2)
    setup.add(3, "b")
    assert setup.work(NOTHING) == 1
    assert setup.is_read(2) == [True]
    setup.time += timedelta(days=1)
    assert setup.work(NOTHING) == 1


def test_it_goes_on_when_the_limit_of_the_subscription_ends(setup):
    setup.add(1)
    until = setup.time + timedelta(hours=3)
    assert setup.work(HarnessError(Fault.LIMIT_REACHED, "No more.", until)) == 1
    assert setup.reader.queue() == Queue(1, unkeyed("No more."), until)
    setup.time += timedelta(hours=2)
    assert setup.work() == 0
    setup.time += timedelta(hours=2)
    assert setup.work(NOTHING) == 1
    assert setup.reader.queue() == Queue()


def test_a_plan_that_fails_or_is_stopped_does_not_block_the_others(setup):
    first = setup.add(1)
    setup.add(2, "b")
    setup.add(3, "c")

    def stopped(_, report):
        setup.desk.stop(setup.homes.get(2).documents[0].id)
        report(None)

    assert setup.work(HarnessError(Fault.TIME_UP, "Too slow."), stopped, NOTHING) == 3
    assert [setup.is_read(one) for one in (1, 2, 3)] == [[False], [False], [True]]
    assert in_english(setup.desk.progress(first).problem) == "Too slow."
    assert setup.work() == 0


def test_a_reading_from_before_is_done_again_once(setup):
    document = setup.add(1)
    setup.work(NOTHING)
    old = setup.homes.get(1).documents[0].reading
    setup.desk.take_over(
        document, old.model_copy(update={"context": None, "at": datetime(2026, 1, 1, tzinfo=UTC)})
    )
    assert setup.work(NOTHING) == 1
    assert setup.work() == 0
