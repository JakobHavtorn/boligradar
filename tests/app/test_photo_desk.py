import io
from datetime import UTC, datetime, timedelta

import pytest
from PIL import Image
from tests.app.fake_harness import FakeHarness
from tests.app.fake_photos import PhotoSite, image, photo_desk
from tests.app.fake_source import FakeAgent, FakeSource, listing

from boligradar.app.home_store import HomeStore, now
from boligradar.app.model_desk import ModelDesk
from boligradar.app.own_question_store import OwnQuestionStore
from boligradar.app.photo_files import PhotoFiles
from boligradar.app.photo_view import PhotosView
from boligradar.app.reading_desk import ReadingDesk
from boligradar.app.reading_store import ReadingStore
from boligradar.app.settings import ModelSettings
from boligradar.facts import own_fact
from boligradar.model import Correction, Home, Photo, PhotoFacts
from boligradar.sources.base import PageMissing, SourceBlocked, SourceUnavailable

KITCHEN = Photo(url="https://photos.example/kitchen", caption="Køkken")
GARAGE = Photo(url="https://photos.example/garage", caption="Garage")
PLAN = Photo(url="https://photos.example/plan", caption="Stueplan", is_floor_plan=True)
TEXT = "Et hus med have."


class Setup:
    def __init__(self, database, run):
        self.database, self.time = database, datetime(2026, 1, 10, tzinfo=UTC)
        self.homes, self.site, self.harness = HomeStore(database), PhotoSite(), FakeHarness()
        self.photos = photo_desk(database, self.site, clock=lambda: self.time)
        self.questions, self.model = (
            OwnQuestionStore(database),
            ModelDesk(database, self.harness, ModelSettings()),
        )
        self.model.switch_on(self.model.account())
        self.readings = ReadingStore(database)
        self.desk = ReadingDesk(self.homes, self.readings, self.questions, self.model, self.photos)
        self._run, self.price = run, 3_000_000
        self.collect(KITCHEN, GARAGE, PLAN)

    def collect(self, *photos, text=TEXT):
        """The agent changes the page, and the collector reads it."""
        page = FakeAgent.page().model_copy(update={"photos": photos, "text": text})
        self.price += 1_000  # The collector reads a page again only after a change in the result list.
        self._run(FakeSource(listing(1, seller="chain", price=self.price)), FakeAgent(home_1=page))

    @property
    def home(self):
        [home] = self.homes.all()
        return home

    def read(self, *answers):
        self.harness.answers += [_filled(one) for one in answers]
        self.desk.read(self.home.id)
        self.desk.wait(20)
        return self.view()

    def view(self):
        return PhotosView.of(self.home, self.photos, self.questions.facts())

    @property
    def files(self):
        return sorted(self.photos.files._files())


def _filled(answer):
    def run(question, _):
        lists: dict[str, list[str]] = {
            key: []
            for key in ("parking", "questions_for_agent", "more_floor_plans")
            if key in question.schema["properties"]
        }
        return dict.fromkeys(question.schema["properties"]) | lists | answer

    return run


def seen(value, number):
    return {"value": value, "photo": number, "confidence": "medium"}


def read_in_text(value, quote):
    return {"value": value, "quote": quote, "confidence": "high"}


@pytest.fixture
def setup(database, run):
    return Setup(database, run)


def test_the_photos_come_after_the_text_and_only_for_what_is_missing(setup):
    assert setup.view().has_new
    assert setup.site.asked == []  # Collecting downloads no photo.
    setup.collect(KITCHEN, GARAGE, PLAN, text="Der er en fritstående garage. Køkkenet er åbent.")
    text = {
        "open_kitchen": read_in_text(True, "Køkkenet er åbent"),
        "parking": [
            {
                "kind": read_in_text("closed", "garage"),
                "cars": None,
                "placement": read_in_text("freestanding", "fritstående garage"),
                "ev_charger": None,
            }
        ],
    }
    view = setup.read(text, {"kitchen_state": seen("Dated", 1), "on_one_floor": seen(True, 3)})
    asked = setup.harness.questions[1].schema["properties"].keys()
    assert not {"open_kitchen", "has_covered_parking", "garage_placement"} & asked
    assert {"kitchen_state", "bedroom_layout"} <= asked
    facts = setup.home.facts
    assert (facts["kitchen_state"].value, facts["kitchen_state"].photo) == ("Dated", KITCHEN.url)
    assert (facts["garage_placement"].value, facts["garage_placement"].photo) == ("Freestanding", None)
    assert [(one.label, one.caption, one.counts) for one in view.seen] == [
        ("Everything on one floor", "Stueplan", True),
        ("State of the kitchen", "Køkken", True),
    ]
    assert "State of the bathroom" in view.not_seen
    assert (view.has_new, view.shown, view.offered) == (False, 3, 3)
    # Nobody pays twice for the same photos.
    setup.read()
    assert len(setup.harness.questions) == 2


def test_a_text_wins_over_a_photo(setup):
    setup.read({}, {"open_kitchen": seen(False, 1)})
    assert setup.home.facts["open_kitchen"].value is False
    setup.collect(KITCHEN, GARAGE, PLAN, text="Køkkenet er åbent.")
    view = setup.read({"open_kitchen": read_in_text(True, "Køkkenet er åbent")})
    assert setup.home.facts["open_kitchen"].value is True
    assert [one.counts for one in view.seen] == [False]


def test_what_the_user_says_is_not_asked(setup):
    correction = Correction(value=None, at=now())
    home = setup.home.model_copy(update={"corrections": {"kitchen_state": correction}})
    [unseen] = setup.photos.unseen([home], setup.questions.facts()).values()
    assert "kitchen_state" not in unseen.facts


def test_new_photos_and_new_questions_make_the_model_look_again(setup):
    setup.read({}, {})
    assert not setup.view().has_new
    setup.collect(KITCHEN, PLAN)
    assert setup.view().has_new
    setup.read({})
    setup.questions.add(own_fact("Fireplace", "Is there a fireplace?"), now())
    assert setup.view().has_new


def test_the_copies_are_small_and_hold_no_notes_of_the_camera(setup):
    notes = Image.Exif()
    notes[0x010E] = "at home"
    setup.site.answers = {
        KITCHEN.url: image(exif=notes),
        GARAGE.url: image((400, 300), "PNG", "RGBA"),
        PLAN.url: image(),
    }
    setup.read({}, {})
    pictures = [Image.open(io.BytesIO(one.data)) for one in setup.harness.questions[1].pictures]
    assert [one.size for one in pictures] == [(1024, 683), (400, 300), (1536, 1024)]
    assert not any(one.getexif() for one in pictures)
    assert pictures[1].getpixel((0, 0)) == (255, 255, 255)  # Black on nothing would be all black.
    assert setup.site.asked == [KITCHEN.url, GARAGE.url, PLAN.url]


def test_a_photo_that_we_cannot_get_costs_only_itself(setup):
    setup.site.answers = {KITCHEN.url: PageMissing("404"), GARAGE.url: b"<html>"}
    view = setup.read({}, {"bedroom_layout": seen("Together", 1)})
    assert (view.shown, view.seen[0].caption) == (1, "Stueplan")


def test_a_photo_that_fails_for_a_moment_comes_later(setup):
    setup.site.answers = {KITCHEN.url: SourceUnavailable("timed out")}
    setup.read({}, {})
    reason = "not in the text, and none of the photos that we could get shows it"
    assert setup.home.why_no_fact("kitchen_state") == reason
    assert not setup.view().has_new  # We leave the site alone for a day.

    setup.time += timedelta(days=2)
    assert setup.view().has_new
    setup.read()  # It fails again, so nobody asks the model about the same photos.
    assert len(setup.harness.questions) == 2

    setup.time += timedelta(days=2)
    setup.site.answers = {}
    view = setup.read({"kitchen_state": seen("New", 1)})
    assert (view.shown, view.has_new, setup.home.facts["kitchen_state"].value) == (3, False, "New")


def test_only_the_look_that_the_page_shows_counts(setup):
    setup.read({}, {"kitchen_state": seen("New", 1)})
    [older] = [one for one in setup.home.listings if one.photo_reading]
    look = older.photo_reading.model_copy(update={"found": PhotoFacts(facts={}, asked=("kitchen_state",))})
    newer = older.model_copy(
        update={"id": 99, "updated": older.updated + timedelta(days=1), "photo_reading": look}
    )
    known = {name: getattr(setup.home, name) for name in Home.model_fields}  # A copy keeps what it remembers.
    home = Home(**known | {"listings": (older, newer)})
    assert "kitchen_state" not in home.facts
    assert home.photo_look == look


def test_a_refusal_stops_the_site_for_a_day(setup):
    setup.site.answers = {KITCHEN.url: SourceBlocked("403")}
    setup.read({})
    assert setup.site.asked == [KITCHEN.url]
    assert setup.desk.progress(setup.home.id).problem == "We could not get the photos: 403."
    assert not setup.view().has_new
    setup.time += timedelta(days=2)
    assert setup.view().has_new


def test_the_files_go_a_while_after_the_home(setup, run):
    setup.read({}, {"kitchen_state": seen("Good", 1)})
    path = setup.view().seen[0].photo
    assert (len(setup.files), path.startswith("/api/photos/")) == (3, True)
    setup.collect(GARAGE)
    setup.photos.tidy()
    assert len(setup.files) == 2  # The photo behind a fact stays.
    run(FakeSource())
    setup.photos.tidy()
    assert len(setup.files) == 2
    setup.time += timedelta(days=400)
    setup.photos.tidy()
    assert setup.files == []
    assert setup.view().seen[0].photo is None


def test_no_photo_goes_out_when_the_limit_is_zero(database, setup):
    desk = photo_desk(database, setup.site, limit=0)
    assert desk.unseen([setup.home], setup.questions.facts()) == {}


def test_the_page_gets_only_files_that_we_made(client, database):
    files = PhotoFiles(database.folder / "photos", PhotoSite())
    assert len(files.get([KITCHEN], lambda: None).photos) == 1
    (database.folder / "secret.jpg").write_bytes(b"x")
    answer = client.get(f"/api/photos/{files.name(KITCHEN.url)}")
    assert (answer.status_code, answer.headers["content-type"]) == (200, "image/jpeg")
    for name in ("no.jpg", "..%2Fsecret.jpg", "*.jpg"):
        assert client.get(f"/api/photos/{name}").status_code == 404


def test_a_home_without_a_fact_from_a_photo_says_why(setup):
    assert setup.home.why_no_fact("kitchen_state", in_text=False) == "no model has looked at the photos"
    setup.read({}, {})
    assert setup.home.why_no_fact("kitchen_state", in_text=False) == "no photo shows it"
    assert setup.home.why_no_fact("open_kitchen") == "not in the text, and no photo shows it"
