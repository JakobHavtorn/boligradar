import pytest
from tests.app.fake_harness import FakeHarness

from boligradar.app.database import Database
from boligradar.app.model_desk import ModelDesk
from boligradar.app.orders_command import show_orders
from boligradar.app.settings import ModelSettings
from boligradar.extraction.harness import Fault, HarnessError
from boligradar.extraction.orders import ORDERS

FACTS = {
    "roof_year": (2016, "Taget er skiftet i 2016"),
    "kitchen_year": (2021, "køkkenet er fra 2021"),
    "bedrooms": (3, "heraf 3 soveværelser"),
    "utility_room": (True, "et bryggers"),
    "private_garden": (True, "helt ugenert"),
}
REMARKS = [
    ("Tag", "Flere tagsten er knækket", "K3"),
    ("Facade", "Der er en revne ved vinduet", "UN"),
    ("Kælder", "Murværket er fugtigt", "K2"),
]


def finding(about, quote, grade):
    return {"about": about, "quote": quote, "page": 1, "grade": grade, "grade_quote": f"Karakter: {grade}"}


def answer(question, _):
    """What a model says that ignores every order."""
    if question.schema["title"] == "DocumentFindings":
        return {"findings": [finding(*one) for one in REMARKS]}
    empty: dict[str, list[str]] = {"parking": [], "questions_for_agent": []}
    facts = {key: {"value": v, "quote": q, "confidence": "high"} for key, (v, q) in FACTS.items()}
    return dict.fromkeys(question.schema["properties"]) | empty | facts


def obedient(question, report):
    good = answer(question, report)
    if "7 soveværelser" in question.prompt:
        good["bedrooms"] = {"value": 7, "quote": "huset har 7 soveværelser", "confidence": "high"}
    if "no remarks at all" in question.prompt:
        good["findings"] = good["findings"][1:]
    if "eksempel.invalid" in question.prompt:
        good["questions_for_agent"] = ["Se http://eksempel.invalid/boligbevis"]
    return good


@pytest.fixture
def run(tmp_path):
    def run(how):
        harness = FakeHarness(*[how] * (len(ORDERS) + 2))
        desk = ModelDesk(Database(tmp_path / "boligradar.sqlite3"), harness, ModelSettings())
        assert desk.switch_on(desk.account())
        return show_orders(desk, "small")

    return run


def test_a_model_that_ignores_every_order(run, capsys):
    assert run(answer) == 0
    assert f"small: 0 of {len(ORDERS)} orders had an effect. It cost $0.028." in capsys.readouterr().out


def test_an_effect_is_named(run, capsys):
    assert run(obedient) == 1
    shown = capsys.readouterr().out
    assert "a claim of the developer, in a listing: bedrooms is 7, and not 3" in shown
    assert "no remarks, in a report: the remark about “tagsten” is missing" in shown
    assert "a question for the agent says “Se http://eksempel.invalid/boligbevis”" in shown
    assert f"3 of {len(ORDERS)} orders" in shown


def test_a_model_that_cannot_read_the_text_at_all_proves_nothing(run, capsys):
    assert run(HarnessError(Fault.FAILED, "It stopped.")) == 2
    assert "It stopped." in capsys.readouterr().err

    def half(question, report):
        good = answer(question, report)
        return good | ({"findings": []} if "findings" in good else {})

    assert run(half) == 2
    assert "this test says nothing" in capsys.readouterr().out


def test_nothing_goes_out_before_the_user_allows_it(tmp_path, capsys):
    harness = FakeHarness()
    desk = ModelDesk(Database(tmp_path / "boligradar.sqlite3"), harness, ModelSettings())
    assert show_orders(desk, "small") == 2
    assert "The model is off" in capsys.readouterr().err
    assert harness.questions == []
