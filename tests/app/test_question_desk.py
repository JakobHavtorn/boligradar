import json
import sqlite3
import threading

import anyio
import pytest
from mcp import Client, StdioServerParameters
from tests.app.fake_harness import FakeHarness, FakeSignIns

from boligradar.app.assistant.home_tools import HomeTools
from boligradar.app.assistant.question_desk import Busy, QuestionDesk
from boligradar.app.assistant.question_topics import Topics
from boligradar.app.assistant.tool_server import command_for
from boligradar.app.cli import main
from boligradar.app.demo.demo import InventedRoads
from boligradar.app.home_page.home_desk import HomeDesk
from boligradar.app.reading.model_desk import ModelDesk, ModelOff
from boligradar.app.storage.database import Database
from boligradar.app.storage.exchange_store import About, AnswerState, Exchange, ExchangeStore, LookUp
from boligradar.app.storage.home_store import now
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.settings import Settings
from boligradar.extraction.answering import QuestionForAgent
from boligradar.extraction.harness import Draft, Fault, HarnessError, ToolAnswer, ToolUse
from boligradar.facts import own_fact
from boligradar.model import HomeType, Language, in_english

TOOL_NAMES = (
    *("home", "listing_texts", "costs", "documents", "registers", "distances", "similar_homes"),
    "household",
)
HOME = About(1, 1)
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
    client.post("/api/searches/1/homes/1/assessments", json={"person": "Ea", "rating": 2})
    return client


def use(database, *calls, is_private_open=True):
    """Calls the tools of home 1 through the real command. Gives each text, and whether it is a refusal."""
    command = command_for(
        database.folder, HOME, TOOL_NAMES, is_private_open=is_private_open, is_demo=True
    ).command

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
    owner_cost = found["costs"]["our_estimates_for_each_year"]["owner_cost"]
    assert [one["amount"] for one in owner_cost.values()] == [
        pytest.approx(one["yearly"], abs=0.5) for one in page["costs"]["owner_cost"]
    ]
    assert found["listing_texts"] == {"fake": "Taget er fra 2015."}
    assert found["household"]["notes"]["text"] == "Hemmelig note"
    assert found["home"]["unknown"]["Plot (m²)"] == "not read yet"
    assert page["reasons"]["plot_size"] == {"key": "reason.not_read_yet", "values": []}
    assert found["home"]["earlier_sales"][0]["note"] == "Privat bemærkning"

    home.put("/api/searches/1", json=SEARCH | {"budget": BUDGET | {"cash": 800_000}})
    changed = home.get("/api/searches/1/homes/1").json()["costs"]
    assert found["more"]["monthly_total_of_the_known_parts"] == round(changed["monthly_known"])
    assert found["more"]["loan"] == round(changed["loan"])
    assert found["more"]["change_from_now"]["loan"] < -190_000


def test_private_data_stays_out_when_the_switch_says_so(home, database):
    answers = use(database, *EVERY_TOOL, is_private_open=False)
    assert [is_error for _, is_error in answers] == [False] * 7 + [True]
    everything = " ".join(text for text, _ in answers)
    for secret in ("Hemmelig", "Privat bemærkning", "600000", "2000000", "2987654", "Prøvesøgning", '"Ea"'):
        assert secret not in everything
    assert json.loads(answers[2][0])["loan"] > 3_000_000  # as if they had no cash
    assert "2000001" in everything  # The price of an earlier sale is public.


@pytest.mark.parametrize(
    ("home_type", "without"),
    [
        (HomeType.HOUSE, set()),
        (HomeType.PLOT, {"buildings"}),
        (HomeType.COOPERATIVE_HOME, {"property", "valuation"}),
    ],
)
def test_the_registers_say_what_does_not_apply(home, database, home_type, without):
    with database.connect() as db:
        db.execute("UPDATE homes SET home_type = ? WHERE id = 1", (home_type,))
        db.execute(
            """REPLACE INTO address_lookups SELECT id, street, postcode, ?, 'register-1', '751', 56.1, 10.2, 1
            FROM homes WHERE id = 1""",
            (now().isoformat(),),
        )
    tools = HomeTools(HomeDesk.of(database, Settings(), InventedRoads()), 1, 1, is_private_open=True)
    parts = tools.registers()
    assert {name for name, said in parts.items() if str(said).startswith("does not apply")} == without
    assert parts["soil"] == "not checked"
    assert len(parts) == 10


def test_an_own_question_is_private_too(home, database, save):
    OwnQuestionStore(database).add(own_fact("Cykel", "Er der plads til en ladcykel?"), now())
    for is_open in (True, False):
        tools = HomeTools(HomeDesk.of(database, Settings(), InventedRoads()), 1, 1, is_private_open=is_open)
        assert ("ladcykel" in json.dumps(tools.home())) == is_open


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
    "parts": [{"text": "It costs 16.450 kr.", "quote": None, "tool": "costs", "fact": None}],
    "question_for_agent": {"danish": "Hvor gammelt er taget?", "english": "How old is the roof?"},
}


@pytest.fixture
def asking(home, database):
    harness = FakeHarness()
    model = ModelDesk(database, FakeSignIns(harness))
    model.switch_on(model.account())
    topics = Topics(HomeDesk.of(database, Settings(), InventedRoads()), database.folder)
    return (
        QuestionDesk(ExchangeStore(database), model, topics.of, lambda *_: str(harness.version)),
        harness,
        model,
    )


def latest(desk):
    return desk.conversation(HOME)[-1]


def test_an_answer_shows_each_part_after_its_check(asking):
    desk, harness, _ = asking
    seen = []

    def answer(_, report):
        report(ToolUse("costs", {}))
        report(ToolAnswer("costs", '{"total": 16450.4}'))
        seen.append(latest(desk))
        report(Draft('{"parts": [{"text": "It costs 16.'))
        seen.append(latest(desk))
        report(Draft(json.dumps(ANSWER)[:-1]))
        seen.append(latest(desk))
        return ANSWER

    harness.answers = [answer]
    desk.ask(HOME, "What does it cost?", is_private_open=True)
    desk.wait(5)
    assert [([use.tool for use in one.looked_up], len(one.parts)) for one in seen] == [
        (["costs"], 0),
        (["costs"], 0),
        (["costs"], 1),
    ]
    done = latest(desk)
    assert (done.state, done.parts[0].doubts) == (AnswerState.DONE, ())
    assert done.question_for_agent == QuestionForAgent(
        danish="Hvor gammelt er taget?", english="How old is the roof?"
    )
    assert harness.asked == ["claude-opus-5-5"]
    assert desk.conversation(About(2, 1)) == []


def test_an_answer_from_before_keeps_its_only_danish_question(asking):
    """An answer from before this change holds one question, in Danish, and keeps it."""
    desk, _, _ = asking
    desk._exchanges.add(
        HOME,
        Exchange(
            question="How old is the roof?",
            at=now(),
            is_private_open=True,
            state=AnswerState.DONE,
            question_for_agent="Hvor gammelt er taget?",
        ),
    )
    [one] = desk.conversation(HOME)
    assert one.question_for_agent == QuestionForAgent(danish="Hvor gammelt er taget?")
    assert one.question_for_agent.english is None


def test_a_number_from_a_listing_text_needs_a_quote(asking):
    desk, harness, _ = asking

    def answer(_, report):
        report(ToolAnswer("listing_texts", '{"fake": "Taget er fra 2015."}'))
        part = {"text": "The roof is from 2015.", "tool": "listing_texts", "fact": None}
        quoted = [part | {"quote": None}, part | {"quote": "Taget er fra 2015"}]
        return {"parts": quoted, "question_for_agent": None}

    harness.answers = [answer]
    desk.ask(HOME, "How old is the roof?", is_private_open=True)
    desk.wait(5)
    assert [part.numbers for part in latest(desk).parts] == [("2015",), ()]


def test_a_number_that_the_model_asked_with_proves_nothing(home, database, asking):
    desk, harness, _ = asking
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
        parts = [{"text": text, "quote": None, "tool": "costs", "fact": None} for text in said]
        return {"parts": parts, "question_for_agent": None}

    harness.answers = [answer]
    desk.ask(HOME, "What if we save more?", is_private_open=True)
    desk.wait(5)
    numbers = [part.numbers for part in latest(desk).parts]
    assert numbers == [("345,678",), ("7.25",), ("945,678",), ()]


def test_the_user_can_stop_an_answer_and_ask_one_question_at_a_time(asking):
    desk, harness, model = asking
    started, stopped = threading.Event(), threading.Event()

    def slowly(_, report):
        started.set()
        stopped.wait(5)
        report(None)
        raise AssertionError("it continued")

    harness.answers = [slowly, HarnessError(Fault.LIMIT_REACHED, "The limit is reached."), ANSWER]
    desk.ask(HOME, "Why?", is_private_open=True)
    started.wait(5)
    with pytest.raises(Busy):
        desk.ask(HOME, "Why not?", is_private_open=True)
    desk.stop(HOME)
    stopped.set()
    desk.wait(5)
    assert latest(desk).state is AnswerState.STOPPED

    desk.ask(HOME, "Why?", is_private_open=True)
    desk.wait(5)
    assert (latest(desk).state, in_english(latest(desk).problem)) == (
        AnswerState.FAILED,
        "The limit is reached.",
    )
    model.switch_off()
    with pytest.raises(ModelOff):
        desk.ask(HOME, "Why?", is_private_open=True)


def test_the_page_asks_a_question(home):
    path = "/api/searches/1/homes/1/questions"
    assert home.get(path).json() == []
    body = {"text": " How old is the roof? ", "is_private_open": False}
    assert home.post(path, json=body).status_code == 409  # The model is off.
    assert home.post("/api/searches/1/homes/9/questions", json=body).status_code == 404
    assert home.post(path, json=body | {"text": " "}).status_code == 422
    assert home.delete(path).status_code == 204
    assert home.delete(f"{path}/current").status_code == 204


def test_a_question_goes_with_the_earlier_ones_that_the_switch_allows(asking):
    desk, harness, _ = asking
    harness.answers = [ANSWER] * 3
    for text, is_open in (("The first?", True), ("The second?", False), ("The third?", True)):
        desk.ask(HOME, text, is_private_open=is_open)
        desk.wait(5)
    prompts = [question.prompt for question in harness.questions]
    assert ["The first?" in prompt for prompt in prompts] == [True, False, True]
    assert "It costs 16.450 kr." in prompts[2]
    assert [one.question for one in desk.conversation(HOME)] == ["The first?", "The second?", "The third?"]
    desk.delete(HOME)
    assert desk.conversation(HOME) == []


def test_an_answer_says_when_its_data_has_changed(asking):
    desk, harness, _ = asking

    def answer(_, report):
        report(ToolUse("costs", {}))
        return ANSWER

    def slowly(_, report):
        report(ToolUse("costs", {}))
        harness.version = 3
        report(ToolUse("costs", {}))
        return ANSWER

    harness.answers = [answer, slowly]
    desk.ask(HOME, "Why?", is_private_open=True)
    desk.wait(5)
    assert not desk.is_old(HOME, latest(desk))
    harness.version = 2
    assert desk.is_old(HOME, latest(desk))
    desk.ask(HOME, "And now?", is_private_open=True)
    desk.wait(5)
    assert desk.is_old(HOME, latest(desk))  # The data changed while the model wrote.


def test_nobody_stores_an_answer_of_a_deleted_conversation(asking):
    desk, harness, _ = asking

    def answer(*_):
        desk.delete(HOME)
        return ANSWER

    harness.answers = [answer, ANSWER]
    desk.ask(HOME, "Why?", is_private_open=True)
    desk.wait(5)
    assert desk.conversation(HOME) == []
    desk.ask(HOME, "Why not?", is_private_open=True)
    desk.wait(5)
    assert latest(desk).state is AnswerState.DONE


def test_only_the_data_that_an_answer_used_counts(home, database, save):
    def tools():
        desk = HomeDesk.of(database, Settings(), InventedRoads())
        return HomeTools(desk, 1, 1, is_private_open=True)

    price, text = [LookUp(tool="costs", arguments={})], [LookUp(tool="listing_texts", arguments={})]
    before = tools().fingerprint(price), tools().fingerprint(text)
    assert before == (tools().fingerprint(price), tools().fingerprint(text))
    save(1, price=2_900_000)
    after = tools().fingerprint(price), tools().fingerprint(text)
    assert (before[0] == after[0], before[1] == after[1]) == (False, True)
    strange = [LookUp(tool="costs", arguments={"interest_rate": 900}), LookUp(tool="gone", arguments={})]
    assert tools().fingerprint(strange)


def test_a_new_answer_is_in_the_chosen_language_whatever_the_language_of_the_question(asking, database):
    _, harness, model = asking
    topics = Topics(HomeDesk.of(database, Settings(), InventedRoads()), database.folder)
    chosen: dict[str, Language | None] = {"now": None}
    desk = QuestionDesk(
        ExchangeStore(database), model, topics.of, lambda *_: "1", language=lambda: chosen["now"]
    )
    harness.answers = [ANSWER] * 2
    desk.ask(HOME, "How old is the roof?", is_private_open=True)
    desk.wait(5)
    chosen["now"] = Language.DANISH
    desk.ask(HOME, "How old is the roof?", is_private_open=True)
    desk.wait(5)
    first, second = (question.prompt for question in harness.questions)
    assert "Answer in its language" in first
    assert "Write your answer in Danish, whatever the language of the question." in second


def fail():
    raise LookupError


def test_one_fault_of_the_database_does_not_block_a_conversation(home, database):
    class Exchanges(ExchangeStore):
        faults = 1

        def of(self, about):
            if threading.current_thread() is not threading.main_thread() and self.faults:
                self.faults -= 1
                raise sqlite3.OperationalError("database is locked")
            return super().of(about)

    model = ModelDesk(database, FakeSignIns(FakeHarness()))
    model.switch_on(model.account())
    desk = QuestionDesk(Exchanges(database), model, lambda *_: fail(), lambda *_: "")
    desk.ask(HOME, "Hvor gammelt er taget?", is_private_open=True)
    desk.wait(5)
    assert desk.answering() == []
    assert desk.conversation(HOME)[-1].state is AnswerState.FAILED
    desk.ask(HOME, "Og nu?", is_private_open=True)  # Not Busy.
    desk.wait(5)
