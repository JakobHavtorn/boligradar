from datetime import UTC, datetime

import pytest
from tests.app.fake_harness import FakeHarness, FakeSignIns

from boligradar.app.assistant.viewing_desk import AlreadyPreparing, ViewingDesk
from boligradar.app.assistant.viewing_page import write_page
from boligradar.app.assistant.viewing_points import register_facts
from boligradar.app.demo.demo import InventedRoads
from boligradar.app.demo.demo_model import prepare_invented_viewing
from boligradar.app.home_page.home_desk import HomeDesk
from boligradar.app.reading.model_desk import ModelDesk
from boligradar.app.storage.settings import Settings
from boligradar.model import (
    Building,
    BuildingKind,
    Buildings,
    Checked,
    Roof,
    Surroundings,
    Unit,
)

SEARCH = {
    "name": "Hemmelig",
    "must": [
        {"field": "price", "op": "<=", "value": 2_345_678},
        {"field": "has_lift", "op": "=", "value": True},
    ],
    "wishes": [{"field": "living_area", "ideal": 120, "worst": 50}, {"field": "home_office", "value": True}],
}
PATH = "/api/searches/1/homes/1/viewing"


@pytest.fixture
def home(client, save, database):
    save(1, price=3_000_000)
    with database.connect() as db:
        db.execute("UPDATE listings SET text = ?", ("Dejligt hus <script>alert(1)</script>",))
    client.post("/api/searches", json=SEARCH).raise_for_status()
    return client


@pytest.fixture
def desk(home, database):
    harness = FakeHarness(*[prepare_invented_viewing] * 3)
    model = ModelDesk(database, FakeSignIns(harness))
    model.switch_on(model.account())
    return ViewingDesk(database, HomeDesk.of(database, Settings(), InventedRoads()), model), harness


def prepare(desk, database, *, is_private_open=True):
    [home] = HomeDesk.of(database, Settings(), InventedRoads()).homes.all()
    return desk.prepare(home, 1, is_private_open=is_private_open)


def test_the_points_come_from_the_search(desk, database):
    made = prepare(desk[0], database)
    assert [one.evidence for one in made.briefing.reasons_for] == [
        "Living area: 120 m², and the wish is best at 120 m², and of no use at 50 m². It is met for 100%"
    ]
    assert [one.evidence for one in made.briefing.reasons_against] == [
        "Price: 3,000,000 kr., and the limit is at most 2,345,678 kr."
    ]
    # A house has no lift, so nobody asks for it.
    assert made.unknown == ("Home office is unknown: the text is not read yet",)


def test_without_private_data_the_model_gets_no_limits(desk, database):
    desk, harness = desk
    made = prepare(desk, database, is_private_open=False)
    [question] = harness.questions
    assert "2,345,678" not in question.prompt
    assert "Hemmelig" not in question.prompt
    assert (made.search, made.briefing.reasons_against) == (None, [])


def test_the_page_shows_no_code_from_a_listing(desk, database):
    made = prepare(desk[0], database)
    page = write_page(made.model_copy(update={"title": "<script>alert(1)</script>"}))
    assert "<script" not in page
    assert "&lt;script&gt;" in page


def test_a_viewing_is_prepared_once_at_a_time(desk, database):
    desk, harness = desk

    def ask_again(*_):
        with pytest.raises(AlreadyPreparing):
            prepare(desk, database)
        return prepare_invented_viewing(harness.questions[0], lambda _: None)

    harness.answers = [ask_again, prepare_invented_viewing]
    prepare(desk, database)
    prepare(desk, database)


def test_the_page_can_be_opened_and_saved(home, save):
    assert home.post(PATH, json={"is_private_open": True}).status_code == 409  # The model is off.
    assert (home.get(PATH).json(), home.get(f"{PATH}/page").status_code) == (None, 404)
    home.put("/api/model/consent", json=home.get("/api/model").json()["account"])
    made = home.post(PATH, json={"is_private_open": True}).json()
    assert (made["reasons_for"], made["reasons_against"], made["is_old"]) == (1, 1, False)
    page = home.get(f"{PATH}/page")
    assert "default-src 'none'" in page.headers["Content-Security-Policy"]
    assert "Questions for the agent" in page.text
    saved = home.get(f"{PATH}/page?as_file=true").headers["Content-Disposition"]
    assert saved.startswith('attachment; filename="viewing-')

    assert home.get(PATH).json()["is_old"] is False
    save(1, price=2_900_000)
    assert home.get(PATH).json()["is_old"] is True


def test_the_page_is_in_the_chosen_language(home, save):
    home.put("/api/language", json={"code": "da"})
    home.put("/api/model/consent", json=home.get("/api/model").json()["account"])
    home.post(PATH, json={"is_private_open": True}).raise_for_status()
    page = home.get(f"{PATH}/page").text
    assert '<html lang="da">' in page
    assert "Spørgsmål til ejendomsmægleren" in page
    assert "Hvad der taler for den" in page
    # A question for the agent stays in Danish, with the English beside it.
    assert "Hvornår er taget skiftet?" in page
    assert "When was the roof replaced?" in page
    # Numbers keep the Danish format in both languages.
    assert "Pris: 3.000.000 kr." in page


def test_what_the_registers_say_becomes_sentences():
    main = Building(
        kind=BuildingKind.HOME,
        build_year=1965,
        rebuilt_year=None,
        area=None,
        living_area=None,
        footprint=None,
        garage=None,
        carport=None,
        floors=1,
        walls=None,
        roof=Roof.CLAY,
        can_have_asbestos_roof=False,
        heating=None,
        extra_heating=None,
    )
    unit = Unit(living_area=1200, rooms=None, bathrooms=None, toilets=None)
    found = Buildings(unit=unit, main=main, basement=0, basement_to_live_in=0, used_attic=0, others=())
    checked = Checked[Buildings](looked_up=datetime(2026, 1, 1, tzinfo=UTC), found=found)
    said = list(register_facts(Surroundings(buildings=checked)))
    assert "The building register (BBR), build year: 1965" in said
    assert "The building register (BBR), living area in m²: 1,200" in said
    assert not any("walls" in one for one in said)
    assert list(register_facts(Surroundings())) == []
