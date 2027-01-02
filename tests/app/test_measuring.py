import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from tests.app.photo_setup import GARAGE, KITCHEN, PLAN, Setup, filled, said, seen

from boligradar.app.measure_command import measure_models
from boligradar.app.reading.measure_desk import MeasureDesk
from boligradar.app.storage.home_store import now
from boligradar.app.storage.label_store import LabelStore, Medium
from boligradar.app.web.api import say_the_detail
from boligradar.app.web.label_api import label_routes
from boligradar.extraction.accuracy import Accuracy
from boligradar.extraction.harness import Fault, HarnessError

TEXT = "Taget er fra 2015. Der er tre soveværelser."
ROOF = {"roof_year": said(2015, "Taget er fra 2015")}


@pytest.fixture
def setup(database, run):
    setup = Setup(database, run)
    setup.collect(KITCHEN, GARAGE, PLAN, text=TEXT)
    return setup


@pytest.fixture
def desk(setup, database):
    return MeasureDesk(
        LabelStore(database), setup.homes, setup.questions, setup.photos, setup.home_readings, setup.model
    )


@pytest.fixture
def page(setup, desk):
    api = FastAPI()
    api.add_exception_handler(HTTPException, say_the_detail)
    api.include_router(label_routes(setup.homes, desk, setup.photos.files))
    return TestClient(api)


def label(desk, home, **facts):
    [material] = desk.materials(home)
    known = desk.facts(home.home_type, material.medium)
    assert facts.keys() <= known.keys()
    desk.labels.label(material, dict.fromkeys(known) | facts, now())


def test_the_answers_of_the_model_stay_hidden_until_there_is_a_label(setup, page):
    setup.read(ROOF | {"kitchen_state": seen("Dated", 1)})
    path = f"/api/homes/{setup.home.id}/labels"
    [part] = page.get(path).json()["parts"]
    assert (part["texts"][0]["text"], part["label"], part["model"]) == (TEXT, None, None)
    assert part["photos"][0]["caption"] == "Køkken"
    assert "Dated" not in str({**part, "questions": []})
    assert page.get(path).json()["has_old_label"] is False
    facts = {one["key"]: None for one in part["questions"]} | {"roof_year": 2015, "bedrooms": 3}
    assert page.put(f"{path}/home", json={"version": part["version"], "facts": facts}).status_code == 204
    [part] = page.get(path).json()["parts"]
    assert (part["label"]["bedrooms"], part["model"]) == (3, {"roof_year": 2015, "kitchen_state": "Dated"})


def test_a_label_is_for_what_the_person_saw(setup, page):
    path = f"/api/homes/{setup.home.id}/labels"
    [part] = page.get(path).json()["parts"]  # No model has read the home, so we show nothing to compare.
    body = {"version": part["version"], "facts": {one["key"]: None for one in part["questions"]}}
    assert page.put(f"{path}/home", json=body | {"facts": {"bedrooms": 3}}).status_code == 422
    wrong = body["facts"] | {"bedrooms": "three"}
    assert page.put(f"{path}/home", json=body | {"facts": wrong}).status_code == 422
    setup.collect(text="Et andet hus.")
    [part] = page.get(path).json()["parts"]
    assert page.put(f"{path}/home", json=body | {"version": part["version"]}).status_code == 204


def test_two_models_get_the_same_labels(setup, desk, capsys):
    setup.read({})
    label(desk, setup.home, roof_year=2015, bedrooms=3, kitchen_state="Dated")
    setup.harness.questions.clear()
    setup.harness.asked.clear()
    setup.harness.answers = [
        # The small model: one wrong quote, repaired; one fact from a photo.
        filled(
            ROOF | {"bedrooms": said(3, "Der er fire soveværelser.")} | {"kitchen_state": seen("Good", 1)}
        ),
        filled({"fact_0": said(3, "Der er tre soveværelser.")}),
        # The large model: it misses the roof and the bedrooms, and agrees about the kitchen.
        filled({"kitchen_state": seen("Dated", 1)}),
    ]
    facts = setup.questions.facts()
    assert measure_models(desk, ["small", "large"], facts) == 0
    assert setup.harness.asked == ["small", "small", "large"]
    small, large = desk.measure("small")[Medium.HOME], desk.measure("large")[Medium.HOME]
    assert small.facts["roof_year"] == Accuracy(right=1)
    assert small.facts["bedrooms"] == Accuracy(right=1)
    assert (small.claims, small.rejected) == (4, 1)
    assert small.seconds == 2
    assert small.facts["kitchen_state"] == Accuracy(wrong=1)
    assert small.after_retry == Accuracy(right=1)  # The bedrooms passed after a retry.
    assert small.evidence["text"].right == 2  # The roof and the bedrooms rest on quotes of the text.
    assert small.evidence["photos"].wrong == 1  # The kitchen rests on a photo.
    assert large.together.missed == 2
    assert large.facts["kitchen_state"] == Accuracy(right=1)
    shown = capsys.readouterr().out
    assert "small, 1 home, 2.0 s each, $0.0040 each" in shown
    assert "Roof replaced" in shown
    assert "facts that rest on a text only" in shown
    assert "We rejected 1 of 4 claims (25%)." in shown

    assert measure_models(desk, ["small", "large"], facts) == 0  # Each model has seen it all.
    assert len(setup.harness.asked) == 3


def test_an_answer_that_nobody_can_use_misses_each_stated_fact(setup, desk, capsys):
    label(desk, setup.home, roof_year=2015, bedrooms=3)
    setup.harness.answers = [{"wrong": "form"}]
    facts = setup.questions.facts()
    assert measure_models(desk, ["small"], facts) == 0
    measured = desk.measure("small")[Medium.HOME]
    assert (measured.trials, measured.unanswered, measured.together.missed) == (1, 1, 2)
    assert "No usable answer for 1 of 1" in capsys.readouterr().out


def test_a_label_without_an_answer_and_an_unknown_cost_are_named(setup, desk, capsys):
    label(desk, setup.home, roof_year=2015)
    setup.harness.answers = [HarnessError(Fault.LIMIT_REACHED, "The limit is reached.")]
    facts = setup.questions.facts()
    assert measure_models(desk, ["small"], facts) == 1
    assert "small was not tried on 1 of 1 homes" in capsys.readouterr().out
    setup.harness.cost = None
    setup.harness.answers = [filled(ROOF)]
    assert measure_models(desk, ["small"], facts) == 0
    assert "1.0 s each, the cost is unknown" in capsys.readouterr().out


def test_a_trial_changes_nothing_about_the_home(setup, desk):
    label(desk, setup.home, roof_year=2015)
    before = setup.home
    setup.harness.answers = [filled(ROOF)]
    desk.try_model(desk.missing("other")[0], "other")
    assert setup.home == before


def test_a_fact_that_passed_after_a_retry_counts_apart(setup, desk):
    label(desk, setup.home, bedrooms=3)
    wrong = {"bedrooms": said(3, "tre værelser")}
    setup.harness.answers = [filled(wrong), filled({"fact_0": said(3, "tre soveværelser")})]
    desk.try_model(desk.missing("small")[0], "small")
    assert desk.measure("small")[Medium.HOME].after_retry == Accuracy(right=1)


def test_a_new_reading_needs_a_new_label(setup, desk):
    label(desk, setup.home, roof_year=2015)
    setup.harness.answers = [filled(ROOF)]
    desk.try_model(desk.missing("small")[0], "small")
    setup.collect(text="Taget er fra 1970.")
    setup.read({})
    assert desk.labels.of(desk.materials(setup.home)[0]) is None
    # What a person said about the old reading still tells how good the model is.
    assert desk.measure("small")[Medium.HOME].facts["roof_year"] == Accuracy(right=1)


def test_an_old_label_of_the_text_or_the_photos_no_longer_counts(setup, desk, page):
    setup.read({})
    material = desk.materials(setup.home)[0]
    # A label of the old text part, written straight into the store.
    desk.labels.label(material._replace(medium=Medium.TEXT), {"roof_year": 2015}, now())
    path = f"/api/homes/{setup.home.id}/labels"
    [part] = page.get(path).json()["parts"]
    assert part["label"] is None
    assert page.get(path).json()["has_old_label"] is True


def test_the_photos_of_a_label_stay_on_this_computer(setup, desk):
    setup.read({})
    label(desk, setup.home)
    setup.collect()  # The page has no photos now.
    setup.photos.tidy()
    assert len(setup.files) == 3


def test_the_command_needs_labels_and_the_consent_of_the_user(setup, desk, capsys):
    facts = setup.questions.facts()
    assert measure_models(desk, ["small"], facts) == 1
    assert "Nobody has labelled a home" in capsys.readouterr().err
    label(desk, setup.home)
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
