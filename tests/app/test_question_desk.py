import json
import threading

import anyio
import pytest
from mcp import Client, StdioServerParameters
from tests.app.fake_harness import FakeHarness

from boligradar.app.cli import main
from boligradar.app.database import Database
from boligradar.app.home_store import HomeStore
from boligradar.app.model_desk import ModelDesk, ModelOff
from boligradar.app.question_desk import Busy, QuestionDesk, State
from boligradar.app.settings import ModelSettings
from boligradar.app.tool_server import TOOL_NAMES, command_for
from boligradar.extraction.harness import Draft, Fault, HarnessError, ToolAnswer, ToolServer, ToolUse

EVERY_TOOL: list[tuple[str, dict[str, object]]] = [(name, {}) for name in TOOL_NAMES]
BUDGET = {"cash": 600_000, "max_loan": 2_000_000}
SEARCH = {
    "name": "Prøvesøgning",
    "budget": BUDGET,
    "must": [{"field": "price", "op": "<=", "value": 2_987_654}],
}


@pytest.fixture
def home(client, save, database):
    save(1, price=3_000_000)
    save(2, price=1_234_567)
    client.post("/api/searches", json=SEARCH)
    with database.connect() as db:
        db.execute("UPDATE listings SET text = 'Taget er fra 2015.' WHERE home_id = 1")
    notes = {"text": "Hemmelig note", "questions": []}
    client.put("/api/homes/1/notes", json=notes)
    sale = {"date": "2015-03-02", "price": 2_000_001, "is_normal": True, "note": "Privat bemærkning"}
    client.put("/api/homes/1/sales", json=[sale])
    client.put("/api/searches/1/homes/1/ratings/Ea", json={"rating": 2})
    return client


def use(database, *calls, is_private_open=True):
    """Calls the tools of home 1 through the real command. Gives each text, and whether it is a refusal."""
    command = command_for(database.folder, 1, 1, is_private_open=is_private_open, is_demo=True).command

    async def run():
        async with Client(StdioServerParameters(command=command[0], args=list(command[1:]))) as one:
            names = [tool.name for tool in (await one.list_tools()).tools]
            assert tuple(names) == TOOL_NAMES
            answers = [await one.call_tool(name, given) for name, given in calls]
            return [(answer.content[0].text, answer.is_error) for answer in answers]

    return anyio.run(run)


@pytest.fixture
def database(tmp_path):
    return Database(tmp_path / "boligradar.sqlite3")


def test_the_tools_answer_with_the_numbers_of_the_page(home, database):
    more = {"extra_cash": 200_000}
    answers = use(database, *EVERY_TOOL, ("costs", more))
    assert not any(is_error for _, is_error in answers)
    found = dict(zip([*TOOL_NAMES, "more"], (json.loads(text) for text, _ in answers), strict=True))
    page = home.get("/api/searches/1/homes/1").json()
    assert found["home"]["known"]["Price (kr.)"] == 3_000_000
    assert found["costs"]["loan"] == round(page["values"]["loan"])
    assert found["listing_texts"] == {"fake": "Taget er fra 2015."}
    assert found["household"]["notes"]["text"] == "Hemmelig note"
    assert found["home"]["unknown"]["Plot (m²)"] == page["reasons"]["plot_size"]
    assert found["home"]["earlier_sales"][0]["note"] == "Privat bemærkning"

    home.put("/api/searches/1", json=SEARCH | {"budget": BUDGET | {"cash": 800_000}})
    changed = home.get("/api/searches/1/homes/1").json()["costs"]
    assert found["more"]["monthly_total_of_the_known_parts"] == round(changed["monthly_known"])
    assert found["more"]["loan"] == round(changed["loan"])
    assert found["more"]["change_from_now"]["loan"] < -190_000


def test_private_data_stays_out_when_the_switch_says_so(home, database):
    answers = use(database, *EVERY_TOOL, is_private_open=False)
    assert [is_error for _, is_error in answers] == [False] * 6 + [True]
    everything = " ".join(text for text, _ in answers)
    for secret in ("Hemmelig", "Privat bemærkning", "600000", "2000000", "2987654", "Prøvesøgning", '"Ea"'):
        assert secret not in everything
    assert json.loads(answers[2][0])["loan"] > 3_000_000  # as if they had no cash
    assert "2000001" in everything  # The price of an earlier sale is public.


def test_the_tools_refuse_another_home_and_strange_numbers(home, database):
    answers = use(
        database,
        ("home", {"home": 2}),
        ("costs", {"home_id": 2}),
        ("costs", {"extra_cash": -700_000}),
        ("costs", {"interest_rate": 900}),
        ("home", {}),
        ("similar_homes", {}),
    )
    assert [is_error for _, is_error in answers] == [True, True, True, True, False, False]
    assert "about one home only" in answers[0][0]


def test_the_command_only_reads(database, home):
    reader = Database(database.folder / "boligradar.sqlite3", read_only=True)
    with pytest.raises(Exception, match="readonly"), reader.connect() as db:
        db.execute("DELETE FROM homes")
    with pytest.raises(LookupError):
        main(["--data", str(database.folder), "tools", "--home", "9", "--search", "1"])


ANSWER = {
    "parts": [{"text": "It costs 16.450 kr.", "quote": None, "tool": "costs"}],
    "question_for_agent": "Hvor gammelt er taget?",
}


@pytest.fixture
def asking(home, database):
    harness = FakeHarness()
    model = ModelDesk(database, harness, ModelSettings())
    model.switch_on(model.account())
    desk = QuestionDesk(model, lambda *_: ToolServer("x", ("run",), TOOL_NAMES))
    return desk, harness, HomeStore(database).get(1), model


def test_an_answer_shows_each_part_after_its_check(asking):
    desk, harness, home, _ = asking
    seen = []

    def answer(_, report):
        report(ToolUse("costs", {}))
        report(ToolAnswer("costs", '{"total": 16450.4}'))
        seen.append(desk.latest(1, 1))
        report(Draft('{"parts": [{"text": "It costs 16.'))
        seen.append(desk.latest(1, 1))
        report(Draft(json.dumps(ANSWER)[:-1]))
        seen.append(desk.latest(1, 1))
        return ANSWER

    harness.answers = [answer]
    desk.ask(home, 1, "What does it cost?", is_private_open=True)
    desk.wait(5)
    assert [(one.looked_up, len(one.parts)) for one in seen] == [
        (["costs"], 0),
        (["costs"], 0),
        (["costs"], 1),
    ]
    done = desk.latest(1, 1)
    assert (done.state, done.parts[0].doubts) == (State.DONE, ())
    assert done.question_for_agent == "Hvor gammelt er taget?"
    assert harness.models == ["claude-opus-5-5"]
    assert desk.latest(2, 1) is None


def test_a_number_from_a_listing_text_needs_a_quote(asking):
    desk, harness, home, _ = asking

    def answer(_, report):
        report(ToolAnswer("listing_texts", '{"fake": "Taget er fra 2015."}'))
        part = {"text": "The roof is from 2015.", "tool": "listing_texts"}
        quoted = [part | {"quote": None}, part | {"quote": "Taget er fra 2015"}]
        return {"parts": quoted, "question_for_agent": None}

    harness.answers = [answer]
    desk.ask(home, 1, "How old is the roof?", is_private_open=True)
    desk.wait(5)
    assert [part.numbers for part in desk.latest(1, 1).parts] == [("2015",), ()]


def test_a_number_that_the_model_asked_with_proves_nothing(home, database, asking):
    desk, harness, one, _ = asking
    ((costs, _),) = use(database, ("costs", {"extra_cash": 345_678, "interest_rate": 7.25}))

    def answer(_, report):
        report(ToolAnswer("costs", costs))
        loan = json.loads(costs)["loan"]
        said = (
            "You save 345,678 kr.",
            "The interest is 7.25%.",
            "You pay 945,678 kr.",
            f"You borrow {loan}",
        )
        parts = [{"text": text, "quote": None, "tool": "costs"} for text in said]
        return {"parts": parts, "question_for_agent": None}

    harness.answers = [answer]
    desk.ask(one, 1, "What if we save more?", is_private_open=True)
    desk.wait(5)
    numbers = [part.numbers for part in desk.latest(1, 1).parts]
    assert numbers == [("345,678",), ("7.25",), ("945,678",), ()]


def test_the_user_can_stop_an_answer_and_ask_one_question_at_a_time(asking):
    desk, harness, home, model = asking
    started, stopped = threading.Event(), threading.Event()

    def slowly(_, report):
        started.set()
        stopped.wait(5)
        report(None)
        raise AssertionError("it went on")

    harness.answers = [slowly, HarnessError(Fault.LIMIT_REACHED, "The limit is reached."), ANSWER]
    desk.ask(home, 1, "Why?", is_private_open=True)
    started.wait(5)
    with pytest.raises(Busy):
        desk.ask(home, 1, "Why not?", is_private_open=True)
    desk.stop(1, 1)
    stopped.set()
    desk.wait(5)
    assert desk.latest(1, 1).state is State.STOPPED

    desk.ask(home, 1, "Why?", is_private_open=True)
    desk.wait(5)
    assert (desk.latest(1, 1).state, desk.latest(1, 1).problem) == (State.FAILED, "The limit is reached.")
    model.switch_off()
    with pytest.raises(ModelOff):
        desk.ask(home, 1, "Why?", is_private_open=True)


def test_the_page_asks_a_question(home):
    path = "/api/searches/1/homes/1/question"
    assert home.get(path).json() is None
    body = {"text": " How old is the roof? ", "is_private_open": False}
    assert home.post(path, json=body).status_code == 409  # The model is off.
    assert home.post("/api/searches/1/homes/9/question", json=body).status_code == 404
    assert home.post(path, json=body | {"text": " "}).status_code == 422
    assert home.delete(path).status_code == 204
