"""A home with a text and photos, and a model that answers what the test wants."""

from datetime import UTC, datetime

from tests.app.fake_harness import FakeHarness, FakeSignIns
from tests.app.fake_photos import PhotoSite, photo_desk
from tests.app.fake_source import FakeAgent, FakeSource, listing

from boligradar.app.home_page.photo_view import PhotosView
from boligradar.app.reading.model_desk import ModelDesk
from boligradar.app.reading.reading_desk import ReadingDesk
from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.reading_store import ReadingStore
from boligradar.model import Photo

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
            ModelDesk(database, FakeSignIns(self.harness)),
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
        self.harness.answers += [filled(one) for one in answers]
        self.desk.read(self.home.id)
        self.desk.wait(20)
        return self.view()

    def view(self):
        return PhotosView.of(self.home, self.photos, self.questions.facts())

    @property
    def files(self):
        return sorted(self.photos.files._files())


def filled(answer):
    def run(question, _):
        lists: dict[str, list[str]] = {
            key: []
            for key in ("parking", "questions_for_agent", "more_floor_plans", "not_real")
            if key in question.schema["properties"]
        }
        return dict.fromkeys(question.schema["properties"]) | lists | answer

    return run


def seen(value, number, quote=None):
    return {"value": value, "photo": number, "confidence": "medium", "quote": quote}


def read_in_text(value, quote):
    return {"value": value, "quote": quote, "confidence": "high"}
