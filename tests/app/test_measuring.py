import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from tests.app.photo_setup import GARAGE, KITCHEN, PLAN, Setup, filled, read_in_text, seen

from boligradar.app.measure_command import measure_models
from boligradar.app.reading.measure_desk import MeasureDesk
from boligradar.app.storage.home_store import now
from boligradar.app.storage.label_store import LabelStore, Medium
from boligradar.app.web.api import say_the_detail
from boligradar.app.web.label_api import label_routes
from boligradar.extraction.accuracy import Accuracy
from boligradar.extraction.harness import Fault, HarnessError

TEXT = "Taget er fra 2015. Der er tre soveværelser."
ROOF = {"roof_year": read_in_text(2015, "Taget er fra 2015")}


@pytest.fixture
def setup(database, run):
    setup = Setup(database, run)
    setup.collect(KITCHEN, GARAGE, PLAN, text=TEXT)
    return setup


@pytest.fixture
def desk(setup, database):
    return MeasureDesk(LabelStore(database), setup.homes, setup.questions, setup.photos, setup.model)


@pytest.fixture
def page(setup, desk):
    api = FastAPI()
    api.add_exception_handler(HTTPException, say_the_detail)
    api.include_router(label_routes(setup.homes, desk, setup.photos.files))
    return TestClient(api)


def label(desk, home, medium, **facts):
    [material] = [one for one in desk.materials(home) if one.medium is medium]
    known = desk.facts(home.home_type, medium)
    assert facts.keys() <= known.keys()
    desk.labels.label(material, dict.fromkeys(known) | facts, now())


def test_the_answers_of_the_model_stay_hidden_until_there_is_a_label(setup, page):
    setup.read(ROOF, {"kitchen_state": seen("Dated", 1)})
    path = f"/api/homes/{setup.home.id}/labels"
    text, photos = page.get(path).json()["parts"]
    assert (text["text"], text["label"], text["model"]) == (TEXT, None, None)
    assert (photos["photos"][0]["caption"], photos["model"]) == ("Køkken", None)
    assert "Dated" not in str({**photos, "questions": []})
    garage = next(one for one in photos["questions"] if one["key"] == "has_covered_parking")
    assert not garage["can_be_no"]
    facts = {one["key"]: None for one in text["questions"]} | {"roof_year": 2015, "bedrooms": 3}
    assert page.put(f"{path}/text", json={"version": text["version"], "facts": facts}).status_code == 204
    text, photos = page.get(path).json()["parts"]
    assert (text["label"]["bedrooms"], text["model"]) == (3, {"roof_year": 2015})
    assert photos["model"] is None


def test_a_label_is_for_what_the_person_saw(setup, page):
    path = f"/api/homes/{setup.home.id}/labels"
    [text] = page.get(path).json()["parts"]  # No model has seen the photos, so we have none to show.
    body = {"version": text["version"], "facts": {one["key"]: None for one in text["questions"]}}
    assert page.put(f"{path}/text", json=body | {"facts": {"bedrooms": 3}}).status_code == 422
    wrong = body["facts"] | {"bedrooms": "three"}
    assert page.put(f"{path}/text", json=body | {"facts": wrong}).status_code == 422
    setup.collect(text="Et andet hus.")
    assert page.put(f"{path}/text", json=body).status_code == 409


def test_two_models_get_the_same_labels(setup, desk, capsys):
    setup.read({}, {})
    label(desk, setup.home, Medium.TEXT, roof_year=2015, bedrooms=3)
    label(desk, setup.home, Medium.PHOTOS, kitchen_state="Dated")
    setup.harness.questions.clear()
    setup.harness.asked.clear()
    setup.harness.answers = [
        filled(ROOF | {"guest_room": read_in_text(True, "et værelse til gæster")}),
        filled({"fact_0": None}),
        filled({"kitchen_state": seen("Good", 1)}),
        filled({}),
        filled({"kitchen_state": seen("Dated", 1)}),
    ]
    facts = setup.questions.facts()
    assert measure_models(desk, ["small", "large"], facts) == 0
    assert setup.harness.asked == ["small", "small", "small", "large", "large"]
    # A trial asks for all facts that photos can show, also for those that the text states.
    assert "has_covered_parking" in setup.harness.questions[2].schema["properties"]
    small, large = desk.measure("small"), desk.measure("large")
    assert small[Medium.TEXT].facts["roof_year"] == Accuracy(right=1)
    assert small[Medium.TEXT].facts["bedrooms"] == Accuracy(missed=1)
    assert (small[Medium.TEXT].claims, small[Medium.TEXT].rejected) == (2, 1)
    assert small[Medium.TEXT].seconds == 2
    assert small[Medium.PHOTOS].facts["kitchen_state"] == Accuracy(wrong=1)
    assert large[Medium.TEXT].together.missed == 2
    assert large[Medium.PHOTOS].facts["kitchen_state"] == Accuracy(right=1)
    shown = capsys.readouterr().out
    assert "small, 1 text, 2.0 s each, $0.0040 each" in shown
    assert "Roof replaced" in shown
    assert "We rejected 1 of 2 quotes (50%)." in shown

    assert measure_models(desk, ["small", "large"], facts) == 0  # Each model has seen it all.
    assert len(setup.harness.asked) == 5


def test_an_answer_that_nobody_can_use_misses_each_stated_fact(setup, desk, capsys):
    label(desk, setup.home, Medium.TEXT, roof_year=2015, bedrooms=3)
    setup.harness.answers = [{"wrong": "form"}]
    facts = setup.questions.facts()
    assert measure_models(desk, ["small"], facts) == 0
    measured = desk.measure("small")[Medium.TEXT]
    assert (measured.trials, measured.unanswered, measured.together.missed) == (1, 1, 2)
    assert "No usable answer for 1 of 1" in capsys.readouterr().out


def test_a_label_without_an_answer_and_an_unknown_cost_are_named(setup, desk, capsys):
    label(desk, setup.home, Medium.TEXT, roof_year=2015)
    setup.harness.answers = [HarnessError(Fault.LIMIT_REACHED, "The limit is reached.")]
    facts = setup.questions.facts()
    assert measure_models(desk, ["small"], facts) == 1
    assert "small was not tried on 1 of 1 texts" in capsys.readouterr().out
    setup.harness.cost = None
    setup.harness.answers = [filled(ROOF)]
    assert measure_models(desk, ["small"], facts) == 0
    assert "1.0 s each, the cost is unknown" in capsys.readouterr().out


def test_a_trial_changes_nothing_about_the_home(setup, desk):
    label(desk, setup.home, Medium.TEXT, roof_year=2015)
    before = setup.home
    setup.harness.answers = [filled(ROOF)]
    desk.try_model(desk.missing("other")[0], "other")
    assert setup.home == before


def test_a_fact_that_passed_after_a_retry_counts_apart(setup, desk):
    label(desk, setup.home, Medium.TEXT, bedrooms=3)
    wrong = {"bedrooms": read_in_text(3, "tre værelser")}
    setup.harness.answers = [filled(wrong), filled({"fact_0": read_in_text(3, "tre soveværelser")})]
    desk.try_model(desk.missing("small")[0], "small")
    assert desk.measure("small")[Medium.TEXT].after_retry == Accuracy(right=1)


def test_a_new_text_needs_a_new_label(setup, desk):
    label(desk, setup.home, Medium.TEXT, roof_year=2015)
    setup.harness.answers = [filled(ROOF)]
    desk.try_model(desk.missing("small")[0], "small")
    setup.collect(text="Taget er fra 1970.")
    assert desk.labels.of(desk.materials(setup.home)[0]) is None
    # What a person said about the old text still tells how good the model is.
    assert desk.measure("small")[Medium.TEXT].facts["roof_year"] == Accuracy(right=1)


def test_the_photos_of_a_label_stay_on_this_computer(setup, desk):
    setup.read({}, {})
    label(desk, setup.home, Medium.PHOTOS)
    setup.collect()  # The page has no photos now.
    setup.photos.tidy()
    assert len(setup.files) == 3


def test_the_command_needs_labels_and_the_consent_of_the_user(setup, desk, capsys):
    facts = setup.questions.facts()
    assert measure_models(desk, ["small"], facts) == 1
    assert "Nobody has labelled a home" in capsys.readouterr().err
    label(desk, setup.home, Medium.TEXT)
    setup.model.switch_off()
    assert measure_models(desk, ["small"], facts) == 1
    assert "The model is off" in capsys.readouterr().err
    assert setup.harness.questions == []


def test_a_field_shows_how_often_it_is_right(client):
    fields = {one["key"]: one for one in client.get("/api/catalogue").json()["fields"]}
    assert (fields["price"]["accuracy"], fields["price"]["is_uncertain"]) == ([], False)
    assert (fields["roof_year"]["accuracy"], fields["roof_year"]["is_uncertain"]) == (
        [{"key": "accuracy.not_measured", "values": []}],
        True,
    )
