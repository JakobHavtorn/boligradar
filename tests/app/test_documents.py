import io
import threading

import pytest
from PIL import Image
from tests.app.fake_harness import FakeHarness, FakeSignIns
from tests.app.fake_source import FakeAgent, FakeSource, listing

from boligradar.app.assistant.home_tools import document_texts
from boligradar.app.demo.demo_pdf import pdf
from boligradar.app.reading.document_desk import DocumentDesk, _asked, context_of
from boligradar.app.reading.model_desk import ModelDesk
from boligradar.app.storage.document_files import DocumentFiles, NotReadable
from boligradar.app.storage.document_store import DocumentStore
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.extraction.harness import Fault, HarnessError
from boligradar.model import (
    Checked,
    DocumentKind,
    Language,
    LocalPlan,
    PlanRules,
    Plans,
    Surroundings,
    in_english,
)
from boligradar.search.red_flags import red_flags

ROOF = "Tagdækning. K3. Der er huller i undertaget mod syd."
REPORT = pdf(ROOF, "")
FOUND = {
    "findings": [
        {
            "about": "Tagdækning",
            "quote": "Der er huller i undertaget",
            "page": 1,
            "grade": "K3",
            "grade_quote": "K3",
        }
    ]
}


class Setup:
    def __init__(self, database, harness, language=lambda: None):
        self.homes, self.harness = HomeStore(database), harness
        self.folder = database.folder / "documents"
        model = ModelDesk(database, FakeSignIns(harness))
        model.switch_on(model.account())
        self.desk = DocumentDesk(
            self.homes, DocumentStore(database), DocumentFiles(self.folder), model, language=language
        )

    @property
    def home(self):
        return self.homes.get(1)

    def add(self, data=REPORT, kind=DocumentKind.CONDITION):
        return self.desk.add(1, kind, "rapport.pdf", data)

    def read(self, document, has_pictures=False):
        self.desk.read(document, has_pictures=has_pictures)
        self.desk.wait(20)


@pytest.fixture
def setup(database, save):
    save(1)
    return Setup(database, FakeHarness())


def test_a_report_gives_a_warning_only_after_a_model_has_read_it(setup):
    document = setup.add()
    assert setup.harness.questions == []  # To add a document sends nothing.
    assert red_flags(setup.home) == []
    setup.harness.answers = [FOUND]
    setup.read(document)
    [flag] = red_flags(setup.home)
    assert in_english(flag.label) == "Serious remarks"
    assert [" ".join(in_english(one) for one in flag.reason)] == [
        "The condition report has 1 of the most serious grade: Tagdækning (page 1)."
    ]
    [stored] = setup.home.documents
    assert (stored.pages, stored.reading.unread) == (2, {2: "no_text"})
    assert document_texts(setup.home) == {"Condition report": "Der er huller i undertaget"}


ELECTRICAL = pdf(
    "Elinstallation. Karakter: risiko for brand. Der er risiko for brand i tavlen.",
    "Stikkontakter. Karakter: ulovlig. Installationen er ulovlig.",
)
ELECTRICAL_FOUND = {
    "findings": [
        {
            "about": "Elinstallation",
            "quote": "Der er risiko for brand i tavlen",
            "page": 1,
            "grade": "Fire",
            "grade_quote": "risiko for brand",
        },
        {
            "about": "Stikkontakter",
            "quote": "Installationen er ulovlig",
            "page": 2,
            "grade": "Unlawful",
            "grade_quote": "ulovlig",
        },
    ]
}


def test_the_state_of_the_electrical_installations_comes_from_the_report(setup):
    """Code sets it from the graded findings, and a page that was not read keeps it unknown."""
    electrical = setup.home.electrical
    assert electrical is not None
    assert electrical.state is None  # No report yet.
    assert in_english(setup.home.why_no_fact("electrical_state")) == (
        "no electrical report that we have read. Add the electrical report to the home"
    )
    document = setup.add(ELECTRICAL, kind=DocumentKind.ELECTRICAL)
    assert setup.home.electrical is not None
    assert setup.home.electrical.state is None
    setup.harness.answers = [ELECTRICAL_FOUND]
    setup.read(document)
    home = setup.home
    assert (home.electrical.state, [one.about for one in home.electrical.findings]) == (
        "Risk of fire or shock",
        ["Elinstallation", "Stikkontakter"],
    )
    assert home.facts["electrical_state"].value == "Risk of fire or shock"


def test_the_electrical_state_stays_unknown_while_a_page_is_not_read(setup):
    """Unknown is not "no": a page without text, which nobody read, keeps the fact unknown."""
    document = setup.add(kind=DocumentKind.ELECTRICAL)
    setup.harness.answers = [ELECTRICAL_FOUND]
    setup.read(document)
    home = setup.home
    reading = home.documents[0].reading
    assert reading is not None  # A page of the report has no text that we read.
    assert reading.unread
    assert home.electrical is not None
    assert (home.electrical.state, in_english(home.electrical.why)) == (
        None,
        "a page of the electrical report is not read",
    )
    assert "electrical_state" not in home.facts


def test_only_remarks_of_the_electrical_report_give_remarks(setup):
    """A finding to examine, or an unlawful one, gives "Remarks"; none gives "No remarks"."""
    document = setup.add(ELECTRICAL, kind=DocumentKind.ELECTRICAL)
    setup.harness.answers = [
        {
            "findings": [
                {
                    "about": "Stikkontakter",
                    "quote": "Installationen er ulovlig",
                    "page": 2,
                    "grade": "Unlawful",
                    "grade_quote": "ulovlig",
                }
            ]
        }
    ]
    setup.read(document)
    assert setup.home.electrical is not None
    assert setup.home.electrical.state == "Remarks"


def test_a_report_that_a_newer_one_replaces_gives_no_warning(setup):
    setup.harness.answers = [FOUND, {"findings": []}]
    setup.read(setup.add())
    assert red_flags(setup.home) != []
    setup.read(setup.add(pdf("Page 1 of a new report, which states no period.")))
    assert red_flags(setup.home) == []


def test_pictures_of_pages_go_out_only_when_the_user_allows_them(setup):
    document = setup.add()
    setup.harness.answers = [FOUND, {"findings": []}]
    setup.read(document, has_pictures=True)
    assert [len(one.pictures) for one in setup.harness.questions] == [0, 1]
    assert setup.harness.questions[1].pictures[0].data.startswith(b"\xff\xd8")
    assert setup.home.documents[0].reading.unread == {}


def test_to_remove_a_document_removes_all_of_it(setup, database):
    document = setup.add()
    setup.harness.answers = [FOUND]
    setup.read(document)
    setup.desk.delete(document)
    assert (setup.home.documents, list(setup.folder.iterdir()), red_flags(setup.home)) == ((), [], [])
    with database.connect() as db:
        assert db.execute("SELECT count(*) FROM document_readings").fetchone()[0] == 0
    assert setup.add() != document  # An open page cannot show the file of another document.


def test_a_document_that_the_user_removes_during_the_reading_stores_nothing(setup, database):
    document, started = setup.add(), threading.Event()

    def answer(question, report):
        started.set()
        setup.desk.delete(document)
        return FOUND

    setup.harness.answers = [answer]
    setup.read(document)
    assert started.is_set()
    assert setup.desk.progress(document).problem is None
    with database.connect() as db:
        assert db.execute("SELECT count(*) FROM document_readings").fetchone()[0] == 0


def test_a_failed_reading_says_why_and_keeps_the_last_one(setup):
    document = setup.add()
    setup.harness.answers = [FOUND, HarnessError(Fault.LIMIT_REACHED, "The limit is reached.")]
    setup.read(document)
    setup.read(document)
    progress = setup.desk.progress(document)
    assert (progress.is_reading, progress.pages) == (False, 0)
    assert in_english(progress.problem) == "The limit is reached."
    assert setup.home.documents[0].reading.findings


def test_a_home_with_two_listings_has_each_document_once(setup, run):
    run(FakeSource(listing(1, seller="chain")), FakeAgent(home_1=FakeAgent.page()))
    assert len(setup.home.listings) == 2
    setup.add()
    assert len(setup.home.documents) == 1


def test_a_picture_of_a_whole_page_is_a_scan(tmp_path):
    files, scan = DocumentFiles(tmp_path), io.BytesIO()
    Image.new("RGB", (595, 842), "white").save(scan, "PDF")
    files.save(1, scan.getvalue())
    files.save(2, REPORT)
    assert [page.is_scan for number in (1, 2) for page in files.pages(number)] == [True, False, False]


def test_only_pdf_files_are_kept(setup):
    with pytest.raises(NotReadable, match="no PDF file"):
        setup.add(b"<html>")
    assert setup.home.documents == ()


def test_the_page_adds_shows_and_removes_a_document(client, save):
    save(1)
    search = client.post("/api/searches", json={"name": "One"}).json()["id"]
    path = "/api/homes/1/documents?kind=condition&name=rapport.pdf"
    document = client.post(path, content=REPORT).json()
    [shown] = client.get(f"/api/searches/{search}/homes/1").json()["documents"]
    assert (shown["label"], shown["pages"], shown["reading"]) == (
        {"key": "doc.condition", "values": []},
        2,
        None,
    )
    file = client.get(f"/api/documents/{document}/file")
    assert (file.content, file.headers["content-type"]) == (REPORT, "application/pdf")
    assert client.get(f"/api/documents/{document}/pages/2").headers["content-type"] == "image/jpeg"
    assert client.get(f"/api/documents/{document}/pages/3").status_code == 404
    refused = client.post(f"/api/documents/{document}/reading", json={"has_pictures": False})
    assert refused.status_code == 409
    assert refused.json()["detail"] == {"key": "error.model_off", "values": []}
    assert client.post(path, content=b"no").status_code == 422
    assert client.post(path.replace("/1/", "/9/"), content=REPORT).status_code == 404
    client.delete(f"/api/documents/{document}")
    assert client.get(f"/api/documents/{document}/file").status_code == 404


def plans(**numbers):
    rules = {"share": None, "floors": None, "height": None, "zone": None} | numbers
    plan = LocalPlan(
        number="123", name="Plan", use=None, since=None, until=None, url=None, rules=PlanRules(**rules)
    )
    found = Checked[Plans](looked_up=now(), found=Plans(adopted=(plan,), proposed=(), nearby=(), near=500))
    return Surroundings(plans=found)


def test_a_plan_is_asked_for_what_the_register_leaves_out(setup):
    home = setup.home.model_copy(update={"surroundings": plans(share=30, part="II")})
    type_, known = _asked(home, DocumentKind.PLAN)
    topics = [one.label for one in type_.topics]
    assert "Share of the plot" not in topics
    assert {"Floors", "Height", "Living all year", "Fences and hedges"} <= set(topics)
    assert "part II of plan 123" in known
    assert "part II" not in _asked(home, DocumentKind.ENERGY)[1]


@pytest.mark.parametrize("doubt", ["is_part_unknown", "differs_by_use"])
def test_a_plan_is_asked_for_a_number_that_can_be_of_another_part_or_use(setup, doubt):
    home = setup.home.model_copy(
        update={"surroundings": plans(share=30, floors=2, height=8.5, **{doubt: True})}
    )
    topics = {one.label for one in _asked(home, DocumentKind.PLAN)[0].topics}
    assert {"Share of the plot", "Floors", "Height"} <= topics


def test_an_amount_in_a_document_changes_no_cost(setup, client):
    search = client.post("/api/searches", json={"name": "One"}).json()["id"]
    path = f"/api/searches/{search}/homes/1"
    before = client.get(path).json()["costs"]
    quote = "Fællesudgiften stiger med 1.250 kr. om måneden fra 1. juli."
    document = setup.add(pdf(quote), DocumentKind.ASSOCIATION)
    setup.harness.answers = [{"findings": [{"about": "Rise in the fees", "quote": quote, "page": 1}]}]
    setup.read(document)
    after = client.get(path).json()
    assert after["costs"] == before
    [shown] = after["documents"]
    assert (shown["advice"], shown["reading"]["findings"][0]["quote"]) == (
        {"key": "doc.advice_legal", "values": []},
        quote,
    )
    assert after["red_flags"] == []


def test_a_reading_follows_the_chosen_language(database, save):
    save(1)
    setup = Setup(database, FakeHarness(), language=lambda: Language.DANISH)
    document = setup.add()
    setup.harness.answers = [FOUND]
    setup.read(document)
    [question] = setup.harness.questions
    assert "Write `about` in Danish" in question.system
    assert "'Tag' or 'Kælder, ydervæg'" in question.system


def test_the_context_of_a_reading_counts_the_language(setup):
    home = setup.home
    danish = context_of(home, DocumentKind.CONDITION, Language.DANISH)
    assert danish != context_of(home, DocumentKind.CONDITION)
    assert danish != context_of(home, DocumentKind.CONDITION, Language.ENGLISH)


def test_a_remark_from_before_keeps_its_language(setup, client):
    """A reading from before the change wrote its remark in another language, and keeps it."""
    search = client.post("/api/searches", json={"name": "One"}).json()["id"]
    document = setup.add()
    setup.harness.answers = [FOUND]  # about "Tagdækning", in Danish
    setup.read(document)
    client.put("/api/language", json={"code": "en"})
    [shown] = client.get(f"/api/searches/{search}/homes/1").json()["documents"]
    assert shown["reading"]["findings"][0]["about"] == "Tagdækning"
