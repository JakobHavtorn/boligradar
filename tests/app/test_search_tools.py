import json

import pytest
from tests.app.fake_harness import FakeSignIns

from boligradar.app.assistant.home_tools import Refused
from boligradar.app.assistant.question_desk import QuestionDesk
from boligradar.app.assistant.question_topics import Topics
from boligradar.app.assistant.search_tools import HomeLimit, SearchTools
from boligradar.app.demo.demo import InventedRoads
from boligradar.app.demo.demo_model import InventedModel
from boligradar.app.home_page.home_desk import HomeDesk
from boligradar.app.reading.model_desk import ModelDesk
from boligradar.app.storage.database import Database
from boligradar.app.storage.exchange_store import About, AnswerState, ExchangeStore, LookUp
from boligradar.app.storage.home_store import now
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.settings import Settings
from boligradar.extraction.answering import Evidence, read_answer
from boligradar.facts import own_fact

SEARCH = {
    "name": "Hemmelig",
    "must": [{"field": "price", "op": "<=", "value": 3_456_789}],
    "wishes": [{"field": "price", "ideal": 1_000_000, "worst": 4_000_000}],
}
ALL = About(1)


@pytest.fixture
def database(tmp_path):
    return Database(tmp_path / "boligradar.sqlite3")  # The name that the program of the tools expects.


@pytest.fixture
def homes(client, save, database):
    for number, price in enumerate((2_000_000, 1_000_000, 3_000_000, 4_000_000), start=1):
        save(number, price=price)
    client.post("/api/searches", json=SEARCH).raise_for_status()
    with database.connect() as db:
        db.execute("UPDATE listings SET text = 'Taget er fra 2015.' WHERE home_id = 1")
    return client


@pytest.fixture
def desk(homes, database):
    return HomeDesk.of(database, Settings(), InventedRoads())


def tools(desk, is_private_open=True):
    return SearchTools(desk, 1, is_private_open=is_private_open)


def ids(answer):
    return [home["id"] for home in answer["homes"]]


def test_homes_come_by_limits_in_the_asked_order(desk):
    find = tools(desk).find_homes
    assert ids(find(["price"], sort_by="price", descending=True)) == [3, 1, 2]
    assert ids(find([], sort_by="score", descending=True, most=2)) == [2, 1]
    cheap = find(["living_area"], [HomeLimit(field="price", op="<=", value=2_500_000)], sort_by="price")
    assert (ids(cheap), cheap["pass_your_limits"], cheap["within_the_limits_of_the_household"]) == (
        [2, 1],
        2,
        3,
    )
    assert cheap["homes"][0]["values"] == {"living_area": 120, "price": 1_000_000}
    everything = find([], sort_by="price", also_outside_the_limits_of_the_household=True)
    assert ids(everything) == [2, 1, 3, 4]


def test_a_home_without_a_value_does_not_pass_and_the_answer_says_how_many_have_one(desk):
    found = tools(desk).find_homes([], [HomeLimit(field="roof_year", op=">=", value=2010)])
    assert found["homes"] == []
    assert found["how_many_have_a_value"]["roof_year"] == "0 of 3, unknown for 3"
    assert found["remarks"] == ["Roof replaced: known for 0 of 3 homes. The model has read the texts of 0."]


@pytest.mark.parametrize(
    "call",
    [
        lambda one: one.find_homes(["secret"]),
        lambda one: one.find_homes([], sort_by="secret"),
        lambda one: one.find_homes([], [HomeLimit(field="price", op="in", value=["a"])]),
        lambda one: one.listing_texts([99]),
        lambda one: one.listing_texts([1] * 6),
        lambda one: one.home(99),
    ],
)
def test_a_strange_question_is_refused(desk, call):
    with pytest.raises(Refused):
        call(tools(desk))


def test_no_tool_reaches_a_home_outside_the_search(desk, homes):
    region = {"name": "Elsewhere", "postcodes": ["8700"]}
    homes.put("/api/searches/1", json=SEARCH | {"regions": [region]}).raise_for_status()
    for is_open in (True, False):
        one = tools(desk, is_open)
        assert ids(one.find_homes([], also_outside_the_limits_of_the_household=True)) == []
        for call in (one.home, lambda number, one=one: one.listing_texts([number])):
            with pytest.raises(Refused):
                call(1)


def test_a_limit_of_the_model_proves_no_number(desk):
    limit = HomeLimit(field="price", op="<=", value=2_750_000)
    evidence = Evidence("Which one is cheap?")
    evidence.add("find_homes", json.dumps(tools(desk).find_homes(["price"], [limit])))
    texts = "It costs 2,750,000 kr.", "It costs 2,000,000 kr."
    parts = [{"text": text, "quote": None, "tool": "find_homes", "homes": [1]} for text in texts]
    checked = read_answer({"parts": parts}, evidence).parts
    assert [part.numbers for part in checked] == [("2,750,000",), ()]


def test_the_texts_and_all_fields_of_a_home(desk):
    assert tools(desk).listing_texts([1])["homes"][0]["texts"] == {"fake": "Taget er fra 2015."}
    assert tools(desk).home(1)["homes"][0]["known"]["Price (kr.)"] == 2_000_000


def test_private_data_stays_out_when_the_switch_says_so(desk, database):
    own = own_fact("Cykel", "Er der plads til en ladcykel?")
    OwnQuestionStore(database).add(own, now())
    for is_open in (True, False):
        one = tools(desk, is_open)
        said = json.dumps([one.find_homes(["price"]), one.home(1)]) + " ".join(one.fields)
        assert (own.key in said) == is_open
        assert ("score_of_100" in said) == is_open
    assert ids(tools(desk, False).find_homes([], sort_by="price")) == [2, 1, 3, 4]
    with pytest.raises(Refused):
        tools(desk, False).household()
    assert "3456789" in json.dumps(tools(desk).household())


def test_an_answer_gets_old_when_one_of_its_homes_changes(desk, database, save):
    look_up = [LookUp(tool="find_homes", arguments={"fields": ["price"], "sort_by": "price", "most": 1})]
    before = tools(desk).fingerprint(look_up)
    save(3, price=3_100_000)
    assert tools(desk).fingerprint(look_up) == before
    save(2, price=900_000)
    assert tools(desk).fingerprint(look_up) != before


def test_a_question_about_the_search_has_its_own_conversation(desk, database):
    model = ModelDesk(database, FakeSignIns(InventedModel()))
    model.switch_on(model.account())
    topics = Topics(desk, database.folder, is_demo=True)
    asking = QuestionDesk(ExchangeStore(database), model, topics.of, topics.fingerprint)
    asking.ask(ALL, "Which are the largest?", is_private_open=True)
    asking.wait(30)
    [exchange] = asking.conversation(ALL)
    assert (exchange.state, exchange.problem) == (AnswerState.DONE, None)
    assert [len(part.homes) for part in exchange.parts][-1] == 0
    assert exchange.remarks
    assert not asking.is_old(ALL, exchange)
    assert asking.conversation(About(1, 1)) == []
    asking.delete(ALL)
    assert asking.conversation(ALL) == []
