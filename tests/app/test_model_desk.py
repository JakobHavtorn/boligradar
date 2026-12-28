from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from tests.app.fake_harness import FakeHarness

from boligradar.app.home_store import now
from boligradar.app.model_api import model_routes
from boligradar.app.model_desk import ModelDesk, ModelOff, Purpose, Versions
from boligradar.app.settings import ModelSettings
from boligradar.extraction.harness import Account, Draft, Event, Fault, HarnessError, Question

QUESTION = Question("system", "prompt", {})
VERSIONS = Versions("1", "2")
SETTINGS = ModelSettings()


def test_nothing_goes_to_a_model_before_the_user_allows_its_account(database):
    harness = FakeHarness({"a": 1})
    desk = ModelDesk(database, harness, SETTINGS)
    with pytest.raises(ModelOff):
        desk.ask(Purpose.READING, QUESTION, VERSIONS)
    assert desk.switch_on(harness.account())
    assert desk.ask(Purpose.READING, QUESTION, VERSIONS).answer == {"a": 1}
    assert harness.models == [SETTINGS.reading]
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

    desk = ModelDesk(database, FakeHarness({"a": "Ask Ea@Example.com"}, writes_slowly), SETTINGS)
    desk.switch_on(desk.account())
    for _ in range(2):
        with pytest.raises(HarnessError) as raised:
            desk.ask(Purpose.ASSISTANT, QUESTION, VERSIONS, report=shown.append)
        assert raised.value.fault is Fault.BAD_REPLY
    assert shown == [Draft('{"a": "Write to ')]


def test_each_call_is_counted_and_only_those_of_today_in_the_total(database):
    limit = HarnessError(Fault.LIMIT_REACHED, "No more")
    desk = ModelDesk(database, FakeHarness({}, limit, {}), SETTINGS)
    desk.switch_on(desk.account())
    desk.ask(Purpose.READING, QUESTION, VERSIONS)
    with pytest.raises(HarnessError):
        desk.ask(Purpose.READING, QUESTION, VERSIONS)
    assert desk.today() == (2, Decimal("0.002"))
    assert ModelDesk(database, FakeHarness(), SETTINGS, lambda: now() + timedelta(days=1)).today().calls == 0
    with database.connect() as db:
        rows = db.execute("SELECT fault, model, prompt_version, schema_version FROM model_calls").fetchall()
    assert [tuple(row) for row in rows] == [
        (None, SETTINGS.reading, "1", "2"),
        ("limit_reached", SETTINGS.reading, "1", "2"),
    ]


def test_the_page_shows_the_account_and_switches_it(database):
    harness, api = FakeHarness(), FastAPI()
    api.include_router(model_routes(ModelDesk(database, harness, SETTINGS), SETTINGS))
    client = TestClient(api)
    state = client.get("/api/model").json()
    assert (state["is_on"], state["account"]) == (False, {"provider": "Provider", "name": "ea@example.com"})
    other = {"provider": "Provider", "name": "bo@example.com"}
    assert client.put("/api/model/consent", json=other).status_code == 409
    assert client.put("/api/model/consent", json=state["account"]).json()["is_on"]
    assert not client.delete("/api/model/consent").json()["is_on"]


def test_the_page_says_why_there_is_no_model(database):
    harness, api = FakeHarness(), FastAPI()
    harness.signed_in = HarnessError(Fault.SIGNED_OUT, "Sign in first.")
    api.include_router(model_routes(ModelDesk(database, harness, SETTINGS), SETTINGS))
    state = TestClient(api).get("/api/model").json()
    assert (state["account"], state["fault"], state["problem"]) == (None, "signed_out", "Sign in first.")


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
    desk = ModelDesk(database, harness, SETTINGS)
    desk.switch_on(harness.account())
    if is_kept:
        assert desk.ask(Purpose.READING, QUESTION, VERSIONS).answer == {"note": answer}
    else:
        with pytest.raises(HarnessError, match="named your account"):
            desk.ask(Purpose.READING, QUESTION, VERSIONS)
