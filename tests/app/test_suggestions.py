import json

import pytest
from tests.app.fake_harness import FakeHarness, FakeSignIns

from boligradar.app.assistant.suggestions import suggest
from boligradar.app.reading.model_desk import ModelDesk
from boligradar.extraction.harness import HarnessError
from boligradar.model import Language
from boligradar.search.fields import FIELDS
from boligradar.search.search import Search

TEXT = "Et stille hus på mindst 120 m² med tre soveværelser, tæt på en station, og helst charmerende."


def limit(words, field, op, value):
    return {"words": words, "field": field, "op": op, "value": value}


def wish(words, field, **changes):
    empty = {"weight": 3, "op": "=", "value": None, "ideal": None, "worst": None, "good": None}
    return empty | {"words": words, "field": field} | changes


AREA = limit("mindst 120 m²", "living_area", ">=", 120)
STATION = wish("tæt på en station", "station_distance", ideal=0.5, worst=2)


@pytest.fixture
def asking(database):
    harness = FakeHarness()
    model = ModelDesk(database, FakeSignIns(harness))
    model.switch_on(model.account())

    def ask(*limits, wishes=(), search=None, **others):
        lists = {"limits": list(limits), "wishes": list(wishes)}
        harness.answers = [lists | {"not_expressible": [], "left_to_the_user": []} | others]
        return suggest(TEXT, search or Search(name="Hemmelig"), FIELDS, model)

    return ask, harness


@pytest.fixture
def ask(asking):
    return asking[0]


def test_suggestions_have_the_form_of_a_search(ask):
    found = ask(AREA, wishes=[STATION, wish("mindst 120 m²", "living_area", good=[120, 160])])
    area, station, size = found.suggestions
    assert (area.limit.field, area.limit.value, area.has_own_number) == ("living_area", 120, False)
    assert (float(station.wish.ideal), station.has_own_number) == (0.5, True)
    assert [float(one) for one in size.wish.good] == [120, 160]
    assert found.refused == 0


@pytest.mark.parametrize(
    "bad",
    [
        limit("mindst 200 m²", "living_area", ">=", 200),  # The user did not write this.
        limit("mindst 120 m²", "living_area", ">=", ["stor"]),
        limit("mindst 120 m²", "living_area", ">=", True),
        limit("mindst 120 m²", "size", ">=", 120),
        limit("mindst 120 m²", "monthly_cost", "<=", 120),  # The budget is the user's own.
        limit("stille", "heating", "in", ["Magic"]),
        limit("stille", "heating", "in", []),
    ],
)
def test_what_does_not_pass_the_check_is_not_used(ask, bad):
    found = ask(bad, AREA)
    assert ([one.limit.field for one in found.suggestions], found.refused) == (["living_area"], 1)


def test_an_answer_in_another_form_is_a_fault(ask):
    with pytest.raises(HarnessError):
        ask(AREA | {"value": "stor"})


def test_a_wish_needs_one_form(ask):
    both = wish("stille", "road_noise", ideal=45, worst=60, good=[40, 50])
    assert ask(wishes=[both, wish("stille", "road_noise")]).refused == 2


def test_a_number_in_letters_is_the_users_own(ask):
    [rooms] = ask(limit("tre soveværelser", "bedrooms", ">=", 3)).suggestions
    assert not rooms.has_own_number


def test_what_the_search_has_is_not_suggested_again(ask):
    [area] = ask(AREA).suggestions
    [station] = ask(wishes=[STATION]).suggestions
    again = ask(AREA, wishes=[STATION], search=Search(name="A", must=(area.limit,), wishes=(station.wish,)))
    assert (again.suggestions, again.refused) == ([], 0)


def test_only_the_limits_and_wishes_go_to_the_model(asking):
    ask, harness = asking
    ask()
    [question] = harness.questions
    assert "Hemmelig" not in question.prompt
    fields = question.schema["$defs"]["_LimitClaim"]["properties"]["field"]["enum"]
    assert not {"loan", "monthly_cost", "weekly_travel", "own_rating"} & set(fields)
    assert "prefixItems" not in json.dumps(question.schema)  # Claude Code refuses such a schema.


def test_words_that_the_user_did_not_write_stay_out(ask):
    real = {"words": "charmerende", "name": "Charme", "question": "Er der stuk?"}
    found = ask(
        not_expressible=[real, real | {"words": "med pool"}],
        left_to_the_user=[{"words": "i Aarhus", "about": "region"}],
    )
    assert ([one.words for one in found.not_expressible], found.left_to_user) == (["charmerende"], [])


def test_the_endpoint_gives_what_the_page_needs(client):
    body = {"text": "A charming home of at least 120 m²"}
    assert client.post("/api/suggestions", json=body).status_code == 409  # The model is off.
    client.put("/api/model/consent", json=client.get("/api/model").json()["account"])
    found = client.post("/api/suggestions", json=body).json()
    assert found["suggestions"][0]["limit"]["value"] == 120
    assert found["not_expressible"][0]["words"] == "charming"


def test_a_name_and_a_question_of_the_model_are_in_the_chosen_language(database):
    empty: dict[str, list[object]] = {
        "limits": [],
        "wishes": [],
        "not_expressible": [],
        "left_to_the_user": [],
    }
    harness = FakeHarness(empty, empty)
    model = ModelDesk(database, FakeSignIns(harness))
    model.switch_on(model.account())
    suggest(TEXT, Search(name="Hemmelig"), FIELDS, model)
    suggest(TEXT, Search(name="Hemmelig"), FIELDS, model, Language.ENGLISH)
    first, second = (question.prompt for question in harness.questions)
    assert first.endswith("The language of the questions and names: that of the description.")
    assert second.endswith("The language of the questions and names: English.")
