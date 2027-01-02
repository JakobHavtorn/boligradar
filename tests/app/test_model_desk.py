from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from tests.app.fake_harness import FakeHarness, FakeSignIns

from boligradar.app.reading.model_desk import Choice, ModelDesk, ModelOff, NoSuchChoice, Purpose
from boligradar.app.storage.home_store import now
from boligradar.app.storage.reading_store import Versions
from boligradar.app.storage.settings import ModelSettings
from boligradar.app.web.api import say_the_detail
from boligradar.app.web.model_api import model_routes
from boligradar.extraction.harness import Account, Draft, Event, Fault, HarnessError, Question

QUESTION = Question("system", "prompt", {})
VERSIONS = Versions("1", "2")
SETTINGS = ModelSettings()


def test_nothing_goes_to_a_model_before_the_user_allows_its_account(database):
    harness = FakeHarness({"a": 1})
    desk = ModelDesk(database, FakeSignIns(harness))
    with pytest.raises(ModelOff):
        desk.ask(Purpose.READING, QUESTION, VERSIONS)
    assert desk.switch_on(harness.account())
    assert desk.ask(Purpose.READING, QUESTION, VERSIONS).answer == {"a": 1}
    assert harness.asked == [SETTINGS.reading]
    # Another account needs a new decision.
    harness.signed_in = Account("Provider", "bo@example.com")
    with pytest.raises(ModelOff):
        desk.ask(Purpose.READING, QUESTION, VERSIONS)
    assert not desk.switch_on(Account("Provider", "ea@example.com"))
    assert len(harness.questions) == 1


def test_an_answer_with_the_name_of_the_account_is_not_kept(database):
    shown: list[Event] = []

    def writes_slowly(_, report):
        report(Draft('{"a": "Write to '))
        report(Draft('{"a": "Write to EA@example.com'))

    desk = ModelDesk(database, FakeSignIns(FakeHarness({"a": "Ask Ea@Example.com"}, writes_slowly)))
    desk.switch_on(desk.account())
    for _ in range(2):
        with pytest.raises(HarnessError) as raised:
            desk.ask(Purpose.ASSISTANT, QUESTION, VERSIONS, report=shown.append)
        assert raised.value.fault is Fault.BAD_REPLY
    assert shown == [Draft('{"a": "Write to ')]


def test_each_call_is_counted_and_only_those_of_today_in_the_total(database):
    limit = HarnessError(Fault.LIMIT_REACHED, "No more")
    desk = ModelDesk(database, FakeSignIns(FakeHarness({}, limit, {})))
    desk.switch_on(desk.account())
    desk.ask(Purpose.READING, QUESTION, VERSIONS)
    with pytest.raises(HarnessError):
        desk.ask(Purpose.READING, QUESTION, VERSIONS)
    assert desk.today() == (2, Decimal("0.002"))
    assert (
        ModelDesk(database, FakeSignIns(FakeHarness()), lambda: now() + timedelta(days=1)).today().calls == 0
    )
    with database.connect() as db:
        rows = db.execute("SELECT fault, model, prompt_version, schema_version FROM model_calls").fetchall()
    assert [tuple(row) for row in rows] == [
        (None, SETTINGS.reading, "1", "2"),
        ("limit_reached", SETTINGS.reading, "1", "2"),
    ]


def test_the_page_shows_the_account_and_switches_it(database):
    harness, api = FakeHarness(), FastAPI()
    api.add_exception_handler(HTTPException, say_the_detail)
    api.include_router(model_routes(ModelDesk(database, FakeSignIns(harness))))
    client = TestClient(api)
    state = client.get("/api/model").json()
    assert (state["is_on"], state["account"]) == (False, {"provider": "Provider", "name": "ea@example.com"})
    other = {"provider": "Provider", "name": "bo@example.com"}
    assert client.put("/api/model/consent", json=other).status_code == 409
    assert client.put("/api/model/consent", json=state["account"]).json()["is_on"]
    assert not client.delete("/api/model/consent").json()["is_on"]


def test_the_page_says_why_there_is_no_model(database):
    harness, api = FakeHarness(), FastAPI()
    api.add_exception_handler(HTTPException, say_the_detail)
    harness.signed_in = HarnessError(Fault.SIGNED_OUT, "Sign in first.")
    api.include_router(model_routes(ModelDesk(database, FakeSignIns(harness))))
    state = TestClient(api).get("/api/model").json()
    assert (state["account"], state["fault"], state["problem"]) == (
        None,
        "signed_out",
        {"key": "raw", "values": ["Sign in first."]},
    )


@pytest.mark.parametrize(
    ("name", "answer", "is_kept"),
    [
        ("ea", "stort areal", True),
        ("Provider", "It names Provider.", True),
        ("ea@example.com", "Write to EA@example.com.", False),
        ("Ea Prøve", "The agent is ea prøve", False),
        ("prøve", "Prøvevej 1", True),
    ],
)
def test_a_name_counts_only_as_whole_words_that_mean_the_account(database, name, answer, is_kept):
    harness = FakeHarness({"note": answer})
    harness.signed_in = Account("Provider", name)
    desk = ModelDesk(database, FakeSignIns(harness))
    desk.switch_on(harness.account())
    if is_kept:
        assert desk.ask(Purpose.READING, QUESTION, VERSIONS).answer == {"note": answer}
    else:
        with pytest.raises(HarnessError, match="named your account"):
            desk.ask(Purpose.READING, QUESTION, VERSIONS)


def two_accounts():
    first, second = FakeHarness({"by": 1}), FakeHarness({"by": 2}, {"by": 2})
    second.signed_in = Account("Provider", "bo@example.com")
    return first, second


def test_the_user_can_choose_another_account_and_its_models(database):
    first, second = two_accounts()
    sign_ins = FakeSignIns(first, second)
    desk = ModelDesk(database, sign_ins)
    assert desk.switch_on(first.account())
    assert [offer.account.name for offer in desk.offers()] == ["ea@example.com", "bo@example.com"]
    choice = Choice("fake:1", "small", "large")
    assert not desk.switch_on(first.account(), choice)  # The page showed another account.
    assert desk.ask(Purpose.READING, QUESTION, VERSIONS).answer == {"by": 1}
    assert desk.switch_on(second.account(), choice)
    # Another desk stands for a new start of the program.
    for one in (desk, ModelDesk(database, sign_ins)):
        assert one.is_on()
        assert one.ask(Purpose.ASSISTANT, QUESTION, VERSIONS).answer == {"by": 2}
    assert (second.asked, desk.reading_model) == (["large", "large"], "small")
    desk.switch_off()
    assert (desk.chosen().id, desk.is_on()) == ("fake:1", False)


def test_the_choice_of_the_settings_is_not_stored_so_that_they_can_change(database):
    first, second = two_accounts()
    desk = ModelDesk(database, FakeSignIns(first, second))
    desk.switch_on(second.account(), Choice("fake:1", "small", "large"))
    usual = desk.offers()[0].choice
    assert desk.switch_on(first.account(), usual)
    assert ModelDesk(database, FakeSignIns(second, first)).chosen().harness is second


@pytest.mark.parametrize(
    "choice",
    [
        Choice("claude-code:/tmp/other", "small", "large"),
        Choice("fake:1", "small", "unknown"),
        Choice("fake:1", "", ""),
    ],
)
def test_only_an_account_and_a_model_of_this_computer_can_be_chosen(database, choice):
    first, second = two_accounts()
    desk = ModelDesk(database, FakeSignIns(first, second))
    with pytest.raises(NoSuchChoice):
        desk.switch_on(second.account(), choice)
    assert desk.chosen().id == "fake:0"


def test_the_page_lists_the_accounts_that_work(database):
    first, second = two_accounts()
    broken = FakeHarness()
    broken.signed_in = HarnessError(Fault.SIGNED_OUT, "Sign in first.")
    api = FastAPI()
    api.add_exception_handler(HTTPException, say_the_detail)
    api.include_router(model_routes(ModelDesk(database, FakeSignIns(first, broken, second))))
    client = TestClient(api)
    offers = client.get("/api/model/accounts").json()
    assert [one["sign_in"] for one in offers] == ["fake:0", "fake:2"]
    body = offers[1]["account"] | {"sign_in": "fake:2", "reading": "small", "assistant": "large"}
    state = client.put("/api/model/consent", json=body).json()
    assert (state["is_on"], state["sign_in"], state["reading"]) == (True, "fake:2", "small")
    assert client.put("/api/model/consent", json=body | {"assistant": "none"}).status_code == 409
