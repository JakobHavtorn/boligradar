import pytest
from tests.app.fake_harness import FakeSignIns

from boligradar.app.assistant.all_search_tools import AllSearchTools
from boligradar.app.assistant.home_tools import Refused
from boligradar.app.assistant.question_desk import QuestionDesk
from boligradar.app.assistant.question_topics import Topics
from boligradar.app.demo.demo import InventedRoads
from boligradar.app.demo.demo_model import InventedModel
from boligradar.app.home_page.home_desk import HomeDesk
from boligradar.app.reading.model_desk import ModelDesk
from boligradar.app.storage.database import Database
from boligradar.app.storage.exchange_store import ALL_SEARCHES, About, AnswerState, ExchangeStore, LookUp
from boligradar.app.storage.settings import Settings
from boligradar.extraction.answering import Doubt

CHEAP = {
    "name": "Billigt",
    "must": [{"field": "price", "op": "<=", "value": 2_500_000}],
    "wishes": [{"field": "price", "ideal": 1_000_000, "worst": 3_000_000}],
}
LARGE = {"name": "Stort", "wishes": [{"field": "living_area", "ideal": 200, "worst": 50}]}


@pytest.fixture
def database(tmp_path):
    return Database(tmp_path / "boligradar.sqlite3")  # The name that the program of the tools expects.


@pytest.fixture
def desk(client, save, database):
    for number, price in enumerate((2_000_000, 1_000_000, 3_000_000), start=1):
        save(number, price=price)
    for search in (CHEAP, LARGE):
        client.post("/api/searches", json=search).raise_for_status()
    return HomeDesk.of(database, Settings(), InventedRoads())


def tools(desk, is_private_open=True):
    return AllSearchTools(desk, is_private_open=is_private_open)


def test_searches_give_their_names_and_homes_and_count_each_home_once(desk):
    listed = tools(desk).searches()
    counts = [
        (one["id"], one["name"], one["within_the_limits_of_the_household"]) for one in listed["searches"]
    ]
    assert counts == [(1, "Billigt", 2), (2, "Stort", 3)]
    assert listed["homes_in_all_searches"] == 3


def test_each_home_comes_with_its_search_and_the_other_searches_that_have_it(desk):
    [first, second] = tools(desk).find_homes(1, ["price"], sort_by="price")["homes"]
    assert (first["id"], first["search"]) == (2, {"id": 1, "name": "Billigt"})
    assert first["also_in_searches"] == ["Stort"]
    assert first["of_the_search"] == ["score_of_100"]  # The price is the same in each search.
    assert second["id"] == 1
    assert tools(desk).household(2)["search"] == {"id": 2, "name": "Stort"}


@pytest.mark.parametrize(
    "call",
    [
        lambda one: one.find_homes(9, ["price"]),
        lambda one: one.home(9, 1),
        lambda one: one.listing_texts(9, [1]),
        lambda one: one.household(9),
    ],
)
def test_a_search_that_does_not_exist_is_refused(desk, call):
    with pytest.raises(Refused):
        call(tools(desk))


def test_the_switch_for_private_data_counts_for_all_searches(desk):
    closed = tools(desk, is_private_open=False)
    with pytest.raises(Refused):
        closed.household(1)
    assert "score_of_100" not in str(closed.find_homes(1, ["price"]))


def test_an_answer_about_a_deleted_search_is_old(desk, client):
    look_up = [LookUp(tool="find_homes", arguments={"search": 2, "fields": ["price"]})]
    before = tools(desk).fingerprint(look_up)
    client.delete("/api/searches/2").raise_for_status()
    assert tools(desk).fingerprint(look_up) != before


@pytest.fixture
def asking(desk, database):
    model = ModelDesk(database, FakeSignIns(InventedModel()))
    model.switch_on(model.account())
    topics = Topics(desk, database.folder, is_demo=True)
    return QuestionDesk(ExchangeStore(database), model, topics.of, topics.fingerprint)


def test_a_conversation_about_all_searches_stays_when_a_search_is_deleted(asking, client):
    asking.ask(ALL_SEARCHES, "Which are the largest?", is_private_open=True)
    asking.wait(60)
    [exchange] = asking.conversation(ALL_SEARCHES)
    assert (exchange.state, exchange.problem) == (AnswerState.DONE, None)
    named = [part for part in exchange.parts if part.homes]
    assert [part.text.split(",")[0] for part in named[:2]] == ["In Billigt", "In Stort"]
    assert [one.search for part in named[:2] for one in part.homes] == [1, 2]
    # The invented model forgets the search with one score, as a real one can.
    assert [part.doubts for part in named[2:]] == [(Doubt.NO_SEARCH,)]
    assert exchange.parts[-1].text == "3 homes are in your 2 searches."
    assert not asking.is_old(ALL_SEARCHES, exchange)
    assert asking.conversation(About(1)) == []
    client.delete("/api/searches/2").raise_for_status()
    [kept] = asking.conversation(ALL_SEARCHES)
    assert asking.is_old(ALL_SEARCHES, kept)
    asking.delete(ALL_SEARCHES)
    assert asking.conversation(ALL_SEARCHES) == []


def test_the_page_asks_about_all_searches(client, desk):
    assert client.get("/api/questions").json() == []
    asked = client.post("/api/questions", json={"text": "Which is cheapest?", "is_private_open": False})
    assert asked.status_code == 409  # The model is off.
