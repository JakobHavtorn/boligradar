from datetime import UTC, datetime

import pytest
from tests.app.test_reading_desk import Reader

from boligradar.app.demo.demo import InventedRoads
from boligradar.app.home_page.home_desk import HomeDesk
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.app.storage.settings import Settings
from boligradar.facts import own_fact
from boligradar.model import in_english
from boligradar.search.fields import FIELDS
from boligradar.search.search import Limit, Op, Search, Sort, Wish, uses_field
from boligradar.search.similar import _WORDS, similar_fields

BIKE = {"name": "Cargo bike", "text": "Is there room for a cargo bike?"}
KEY = own_fact(BIKE["name"], BIKE["text"]).key


def search(**changes):
    return {"name": "Aarhus", "regions": [], "home_types": ["house"]} | changes


@pytest.fixture
def reader(database, save, client):
    reader = Reader(database, save)
    reader.model.switch_on(reader.model.account())
    region = {"name": "A", "postcodes": reader.home.areas and [reader.home.address.postcode]}
    client.post("/api/searches", json=search(regions=[region])).raise_for_status()
    return reader


def counts(client):
    [one] = client.get("/api/own-questions").json()
    return {key: one[key] for key in ("yes", "no", "not_stated", "waiting")}


def test_an_answer_becomes_a_field(reader, client):
    reader.write("Der er en stor cykelkælder.")
    assert client.post("/api/own-questions", json=BIKE).status_code == 201
    assert counts(client) == {"yes": 0, "no": 0, "not_stated": 0, "waiting": 1}
    house = client.get("/api/searches/1/homes/1").json()
    assert (house["values"][KEY], house["reasons"][KEY]) == (
        None,
        {"key": "reason.text_not_read", "values": []},
    )

    reader.answers(
        {
            KEY: {
                "value": True,
                "confidence": "high",
                "evidence": [{"text": "text:fake", "quote": "stor cykelkælder"}],
            }
        }
    )
    reader.read()
    [asked] = reader.harness.questions
    assert BIKE["text"] in asked.schema["properties"][KEY]["description"]
    assert counts(client) == {"yes": 1, "no": 0, "not_stated": 0, "waiting": 0}
    house = client.get("/api/searches/1/homes/1").json()
    assert house["values"][KEY] is True
    assert KEY in house["from_model"]
    [fact] = [one for one in house["reading"]["facts"] if one["key"] == KEY]
    assert (fact["label"], fact["evidence"][0]["quote"]) == (
        {"key": "raw", "values": ["Cargo bike"]},
        "stor cykelkælder",
    )

    field = next(one for one in client.get("/api/catalogue").json()["fields"] if one["key"] == KEY)
    assert (field["label"], field["kind"]) == ({"key": "raw", "values": ["Cargo bike"]}, "yes_no")
    without = search(must=[{"field": KEY, "op": "=", "value": False}])
    assert client.post("/api/evaluate", json=without).json()["order"] == []
    groups = client.post(f"/api/groups?by={KEY}", json=search()).json()["groups"]
    assert [(one["value"], one["considered"]) for one in groups] == [(True, 1)]

    client.put(f"/api/homes/1/facts/{KEY}", json={"value": False}).raise_for_status()
    assert client.post("/api/evaluate", json=without).json()["order"] == [1]
    assert counts(client)["no"] == 1


def test_a_text_that_says_nothing_is_not_a_no(reader, client):
    client.post("/api/own-questions", json=BIKE)
    reader.answers({})
    reader.read()
    assert counts(client) == {"yes": 0, "no": 0, "not_stated": 1, "waiting": 0}
    house = client.get("/api/searches/1/homes/1").json()
    assert (house["values"][KEY], house["reasons"][KEY]) == (
        None,
        {"key": "reason.not_in_text", "values": []},
    )


def test_a_question_that_came_after_the_reading_waits(reader, client):
    reader.answers({})
    reader.read()
    assert not reader.view().is_old
    client.post("/api/own-questions", json=BIKE)
    assert reader.view().is_old
    assert "Cargo bike" not in [in_english(one) for one in reader.view().not_stated]
    house = client.get("/api/searches/1/homes/1").json()
    assert house["reasons"][KEY] == {"key": "reason.text_not_read", "values": []}


def test_a_search_that_is_on_its_way_loses_a_removed_question(database):
    desk = HomeDesk.of(database, Settings(), InventedRoads())
    gone = Limit(field="own_gone", op=Op.EQUAL, value=True)
    asked = Search(name="A", must=(gone,), wishes=(Wish(field="own_gone"),), sort=Sort(field="own_gone"))
    assert desk.assessor.evaluate([], asked, None).matches == []


def test_a_removed_question_leaves_the_searches_and_keeps_its_answers(database, client):
    client.post("/api/own-questions", json=BIKE)
    limit, wish = {"field": KEY, "op": "=", "value": True}, {"field": KEY, "value": True}
    both = search(must=[limit], wishes=[wish], sort={"field": KEY})
    assert client.post("/api/searches", json=both).status_code == 201
    client.delete(f"/api/own-questions/{KEY}").raise_for_status()
    [stored] = SearchStore(database).all().values()
    assert not uses_field(stored, KEY)
    assert client.get("/api/own-questions").json() == []
    assert client.post("/api/evaluate?search_id=1", json=search()).status_code == 200
    assert client.post("/api/searches", json=both).status_code == 422
    with database.connect() as db:
        [visit] = db.execute("SELECT search FROM visits").fetchall()
    assert KEY not in visit["search"]


@pytest.mark.parametrize(
    ("question", "key", "values"),
    [
        (BIKE | {"name": "Other"}, "error.already_ask", ["Cargo bike"]),
        ({"name": "cargo BIKE", "text": "Something else?"}, "error.name_taken", ["cargo BIKE"]),
        ({"name": "Lift", "text": "Something else?"}, "error.name_taken", ["Lift"]),
    ],
)
def test_the_same_question_or_name_is_refused(client, question, key, values):
    client.post("/api/own-questions", json=BIKE)
    answer = client.post("/api/own-questions", json=question)
    assert (answer.status_code, answer.json()["detail"]) == (409, {"key": key, "values": values})


def test_the_number_of_questions_has_a_limit(database, client):
    for number in range(20):
        question = own_fact(f"N{number}", f"Question {number}?")
        OwnQuestionStore(database).add(question, datetime(2026, 1, 1, tzinfo=UTC))
    assert client.post("/api/own-questions", json=BIKE).json()["detail"] == {
        "key": "error.most_questions",
        "values": ["20"],
    }


def test_a_question_gets_a_hint_to_what_we_have():
    assert set(FIELDS) > set(_WORDS)
    assert "Lift" in [in_english(one) for one in similar_fields("Er der  ELEVATOR i ejendommen?")]
    assert [in_english(one) for one in similar_fields("Is there much traffic noise?")] == ["Road noise"]
    assert similar_fields("Er der plads til en ladcykel?") == []
    assert similar_fields(BIKE["text"]) == []


def test_the_key_follows_from_the_question():
    assert own_fact("A", "Is  there room? ").key == own_fact("B", "is there room?").key


@pytest.mark.parametrize("path", ["/api/evaluate?", f"/api/groups?by={KEY}&"])
def test_a_question_can_go_away_while_a_search_with_it_is_on_its_way(reader, client, monkeypatch, path):
    client.post("/api/own-questions", json=BIKE).raise_for_status()
    fields, reads = OwnQuestionStore.fields, []

    def gone_after_the_check(store):
        reads.append(1)
        return fields(store) if len(reads) == 1 else FIELDS

    monkeypatch.setattr(OwnQuestionStore, "fields", gone_after_the_check)
    limits = search(must=[{"field": KEY, "op": "=", "value": True, "if_unknown": "exclude"}])
    assert client.post(f"{path}show=hidden", json=limits).status_code == 200
