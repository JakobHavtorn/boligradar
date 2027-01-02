import sqlite3
import threading
from datetime import date

import pytest
from tests.app.fake_harness import FakeHarness, FakeSignIns
from tests.app.fake_photos import photo_desk

from boligradar.app.home_page.photo_view import PhotosView
from boligradar.app.home_page.reading_view import ReadingView
from boligradar.app.reading.model_desk import ModelDesk, ModelOff
from boligradar.app.reading.reading_desk import ReadingDesk, ReadingState
from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.reading_store import ReadingStore
from boligradar.extraction.harness import Fault, HarnessError
from boligradar.model import in_english

TEXT = "Taget er fra 2015. Haven er stor."


class Reader:
    def __init__(self, database, save):
        self.database = database
        self.homes, self.readings = HomeStore(database), ReadingStore(database)
        self.harness = FakeHarness()
        self.model = ModelDesk(database, FakeSignIns(self.harness))
        self.questions = OwnQuestionStore(database)
        self.photos = photo_desk(database)
        self.desk = ReadingDesk(self.homes, self.readings, self.questions, self.model, self.photos)
        save(1)
        self.write(TEXT)

    @property
    def home(self):
        [home] = self.homes.all()
        return home

    def write(self, text):
        """The agent writes a text."""
        with self.database.connect() as db:
            db.execute("UPDATE listings SET text = ?", (text,))

    def answers(self, *answers):
        self.harness.answers = [fill(one) if isinstance(one, dict) else one for one in answers]

    def read(self):
        self.desk.read(self.home.id)
        self.desk.wait(10)

    def view(self):
        readings = self.readings.of_listings(one.id for one in self.home.listings)
        facts = self.questions.facts()
        photos = PhotosView.of(self.home, self.photos, facts)
        return ReadingView.of(self.home, readings, self.desk.progress(self.home.id), facts, photos)


def fill(answer):
    """Nulls for what the answer leaves out, as a model must give them."""

    def run(question, _):
        names = question.schema["properties"]
        lists: dict[str, list[str]] = {key: [] for key in ("parking", "questions_for_agent") if key in names}
        return dict.fromkeys(names) | lists | answer

    return run


def roof(year, quote):
    return {"roof_year": {"value": year, "quote": quote, "confidence": "high"}}


@pytest.fixture
def reader(database, save):
    reader = Reader(database, save)
    reader.model.switch_on(reader.model.account())
    return reader


def test_the_facts_of_a_text_are_stored_with_their_quotes(reader):
    assert reader.view().has_new_text
    reader.answers(roof(2015, "Taget er fra 2015") | {"questions_for_agent": ["Hvor stor er haven?"]})
    reader.read()
    view = reader.view()
    [text] = view.texts
    assert [(in_english(one.label), one.value, one.quote) for one in text.facts] == [
        ("Roof replaced", 2015, "Taget er fra 2015")
    ]
    assert "Bedrooms" in [in_english(one) for one in text.not_stated]
    assert "Balcony" not in text.not_stated
    assert (view.has_new_text, view.questions, text.is_old) == (False, ["Hvor stor er haven?"], False)


class OneHome:
    """Supplies one home, once."""

    def __init__(self, home_id: int) -> None:
        self.homes = [home_id]

    def next(self) -> int | None:
        return self.homes.pop() if self.homes else None

    def done(self, home_id: int, error: Exception | None) -> None:
        assert error is None


def test_only_a_press_reads_a_text_again_that_has_not_changed(reader):
    reader.answers(roof(2015, "Taget er fra 2015"), {})
    reader.read()
    reader.desk.supply = OneHome(reader.home.id)
    reader.desk.wake()
    reader.desk.wait(5)
    assert (len(reader.harness.questions), reader.desk.supply.homes) == (1, [])
    reader.read()
    [text] = reader.view().texts
    assert (len(reader.harness.questions), text.facts, text.changes) == (2, [], [])


def test_a_changed_text_marks_the_facts_as_old_and_shows_the_change(reader):
    reader.answers(roof(2015, "Taget er fra 2015"), {})
    reader.read()
    assert reader.home.facts["roof_year"].value == 2015
    reader.write("Haven er stor. Der er et bryggers.")
    assert "roof_year" not in reader.home.facts
    assert in_english(reader.home.why_no_fact("roof_year")) == "the text has changed since the model read it"
    [text] = reader.view().texts
    assert text.is_old
    assert (text.changes[0].removed, text.changes[0].added) == (
        ["Taget er fra 2015."],
        ["Der er et bryggers."],
    )
    reader.read()
    [text] = reader.view().texts
    assert (text.is_old, text.facts) == (False, [])
    assert text.changes[0].removed == ["Taget er fra 2015."]


def test_each_claim_is_stored_also_a_rejected_one(reader):
    wrong = {"fact_0": roof(2015, "Nyt tag")["roof_year"]}
    reader.answers(roof(2015, "Nyt tag"), wrong, wrong)
    reader.read()
    [text] = reader.view().texts
    assert (text.facts, [in_english(one) for one in text.unverified]) == ([], ["Roof replaced"])
    with reader.database.connect() as db:
        rows = db.execute("SELECT fact, number, rejected FROM reading_attempts").fetchall()
    assert [tuple(row) for row in rows] == [("roof_year", one, "no_such_quote") for one in (1, 2, 3)]


def test_a_home_reads_each_text_once_and_a_fact_names_its_listing(reader, database):
    home = reader.home
    with database.connect() as db:
        copied = [row["name"] for row in db.execute("PRAGMA table_info(listings)") if row["name"] != "id"]
        given = ", ".join({"source": "?", "text": "?"}.get(name, name) for name in copied)
        for number, text in enumerate([TEXT.upper(), "Der er et bryggers."]):
            values = {"source": f"other {number}", "text": text}
            db.execute(
                f"INSERT INTO listings ({', '.join(copied)}) SELECT {given} FROM listings "
                "WHERE home_id = ? LIMIT 1",
                (*(values[name] for name in copied if name in values), home.id),
            )
    reader.answers(roof(2015, "taget er fra 2015"), {})
    reader.read()
    assert len(reader.harness.questions) == 2
    assert len(reader.view().texts) == 2


def test_nothing_is_sent_without_a_text_or_while_the_model_is_off(reader):
    reader.write(None)
    reader.read()
    assert (reader.harness.questions, reader.view().texts) == ([], [])
    reader.model.switch_off()
    with pytest.raises(ModelOff):
        reader.desk.read(reader.home.id)


def test_a_fault_shows_and_the_next_try_works(reader):
    reader.answers(HarnessError(Fault.LIMIT_REACHED, "The limit is reached."), {})
    reader.read()
    assert in_english(reader.view().problem) == "The limit is reached."
    assert reader.view().has_new_text
    reader.read()
    assert (reader.view().problem, reader.view().has_new_text) == (None, False)


def test_the_user_can_stop_it(reader):
    started, stopped = threading.Event(), threading.Event()

    def slowly(_, report):
        started.set()
        stopped.wait(5)
        report(None)
        raise AssertionError("it continued")

    reader.answers(slowly)
    home = reader.home.id
    reader.desk.read(home)
    started.wait(5)
    assert reader.desk.progress(home).state is ReadingState.READING
    reader.desk.stop(home)
    stopped.set()
    reader.desk.wait(5)
    assert reader.desk.progress(home) == (ReadingState.IDLE, None)
    assert reader.view().has_new_text


def test_the_page_reads_a_home(client, save):
    save(1)
    assert client.post("/api/homes/1/reading").status_code == 409  # The model is off.
    assert client.post("/api/homes/9/reading").status_code == 404
    assert client.delete("/api/homes/1/reading").status_code == 204


def test_a_fact_is_a_value_that_a_search_can_use(client, database, save):
    reader = Reader(database, save)
    reader.model.switch_on(reader.model.account())
    search = {"name": "A", "must": [{"field": "roof_year", "op": ">=", "value": 2010}]}
    search_id = client.post("/api/searches", json=search).json()["id"]
    page = f"/api/searches/{search_id}/homes/1"
    before = client.get(page).json()
    assert before["reasons"]["roof_year"] == {"key": "reason.text_not_read", "values": []}
    assert before["read_by_model"] is False

    reader.answers(roof(2015, "Taget er fra 2015"))
    reader.read()
    home = client.get(page).json()
    assert home["read_by_model"] is True
    assert (home["values"]["roof_year"], home["failures"]) == (2015, [])
    assert "roof_year" in home["from_model"]
    assert home["stated"]["roof_year"][0]["model_found_it_in"] == "text"
    assert home["reasons"]["bedrooms"] == {"key": "reason.not_in_text", "values": []}
    assert "balcony" in home["not_applicable"]


def test_the_user_wins_over_the_model_also_after_the_next_reading(client, database, save):
    reader = Reader(database, save)
    reader.model.switch_on(reader.model.account())
    search_id = client.post("/api/searches", json={"name": "A"}).json()["id"]
    page, fact = f"/api/searches/{search_id}/homes/1", "/api/homes/1/facts/roof_year"
    reader.answers(roof(2015, "Taget er fra 2015"), roof(2016, "Taget er fra 2016"))
    reader.read()
    assert client.put(fact, json={"value": 1990}).status_code == 204
    reader.write("Taget er fra 2016.")
    reader.read()
    home = client.get(page).json()
    assert (home["values"]["roof_year"], home["stated"]["roof_year"][0]["source"]) == (1990, None)
    assert "roof_year" not in home["from_model"]

    client.put(fact, json={"value": None})
    home = client.get(page).json()
    assert home["values"]["roof_year"] is None
    assert home["reasons"]["roof_year"] == {"key": "reason.rejected", "values": []}

    client.delete(fact)
    assert client.get(page).json()["values"]["roof_year"] == 2016


def test_only_a_value_that_the_fact_can_have_is_stored(client, save):
    save(1)
    assert client.put("/api/homes/1/facts/roof_year", json={"value": "old"}).status_code == 422
    assert client.put("/api/homes/1/facts/has_lift", json={"value": 1}).status_code == 422
    assert client.put("/api/homes/1/facts/view", json={"value": "Mars"}).status_code == 422
    assert client.put("/api/homes/1/facts/price", json={"value": 1}).status_code == 404


def test_one_fault_of_the_database_does_not_end_all_readings(reader, monkeypatch):
    home, get = reader.home.id, reader.homes.get
    faults = [sqlite3.OperationalError("database is locked")]
    monkeypatch.setattr(reader.homes, "get", lambda one: fail(faults.pop()) if faults else get(one))
    reader.answers(roof(2015, "Taget er fra 2015"))
    reader.desk.read(home)
    reader.desk.wait(5)
    progress = reader.desk.progress(home)
    assert (progress.state, progress.problem is None) == (ReadingState.IDLE, False)
    reader.read()
    assert reader.desk.progress(home).problem is None
    assert reader.home.facts["roof_year"].value == 2015


def fail(error):
    raise error


def test_a_state_that_does_not_fit_the_year_of_renewal_shows_beside_it(client, save):
    save(1)
    search_id = client.post("/api/searches", json={"name": "A"}).json()["id"]
    page, this_year = f"/api/searches/{search_id}/homes/1", date.today().year

    def say(fact, value):
        assert client.put(f"/api/homes/1/facts/{fact}", json={"value": value}).status_code == 204
        return client.get(page).json()["not_fitting"]

    assert say("bathroom_state", "Dated") == {}  # The text gives no year.
    assert say("bathroom_year", this_year - 10) == {"bathroom_state": "bathroom_year"}
    assert say("bathroom_state", "Good") == {}
    assert say("kitchen_year", this_year - 8) == {}
    assert say("kitchen_state", "New") == {"kitchen_state": "kitchen_year"}
