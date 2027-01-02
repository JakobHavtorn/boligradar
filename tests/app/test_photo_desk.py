import io
import threading
from datetime import timedelta

import pytest
from PIL import Image
from tests.app.fake_photos import PhotoSite, image, photo_desk
from tests.app.fake_source import FakeSource
from tests.app.photo_setup import GARAGE, KITCHEN, PLAN, Setup, said, seen

from boligradar.app.storage.home_store import now
from boligradar.app.storage.photo_files import PHOTOS_FOLDER, PhotoFiles, PhotosUnavailable
from boligradar.app.storage.search_store import SearchStore
from boligradar.facts import own_fact
from boligradar.model import in_english
from boligradar.search.search import Search
from boligradar.sources.base import PageMissing, SourceBlocked, SourceUnavailable


@pytest.fixture
def setup(database, run):
    return Setup(database, run)


def test_the_texts_and_the_photos_are_read_in_one_question(setup):
    setup.collect(KITCHEN, GARAGE, PLAN, text="Køkkenet er åbent mod stuen.")
    view = setup.read({"open_kitchen": said(True, "Køkkenet er åbent")} | {"kitchen_state": seen("Dated", 1)})
    assert len(setup.harness.questions) == 1  # One task reads the texts and the photos together.
    question = setup.harness.questions[0]
    assert "Køkkenet er åbent" in question.prompt
    assert "1: a photo. The agent calls it 'Køkken'" in question.prompt
    facts = setup.home.facts
    assert (facts["kitchen_state"].value, facts["kitchen_state"].photo) == ("Dated", KITCHEN.url)
    assert (facts["open_kitchen"].value, facts["open_kitchen"].photo) == (True, None)
    assert [(in_english(one.label), one.value) for one in view.facts] == [
        ("Open kitchen", True),
        ("State of the kitchen", "Dated"),
    ]
    assert (view.is_old, view.news, view.photos_offered, view.photos_shown, view.photos_missed) == (
        False,
        [],
        3,
        3,
        0,
    )


def test_a_fact_from_a_photo_can_also_cite_the_text(setup):
    setup.collect(KITCHEN, GARAGE, PLAN, text="Villa fra 1961. Badeværelset er renoveret i 2015.")
    setup.read({"bathroom_state": seen("Good", 1, "renoveret i 2015")})
    [fact] = setup.view().facts
    [picture, quote] = fact.evidence
    assert (quote.source, quote.quote) == ("chain", "renoveret i 2015")
    assert (picture.photo or "").startswith("/api/photos/")
    assert picture.caption == "Køkken"


def test_a_press_reads_the_whole_home_again(setup):
    setup.read({"kitchen_state": seen("Dated", 1)})
    assert len(setup.harness.questions) == 1
    view = setup.read({})
    assert len(setup.harness.questions) == 2
    assert view.facts == []
    assert "kitchen_state" not in setup.home.facts


def test_new_photos_and_new_questions_make_the_reading_old(setup):
    setup.read({}, {})
    assert not setup.view().is_old
    setup.collect(KITCHEN, PLAN)
    assert setup.view().is_old
    assert setup.view().news == ["photos"]
    setup.read({})
    setup.questions.add(own_fact("Fireplace", "Is there a fireplace?"), now())
    assert setup.view().is_old
    assert setup.view().news == ["questions"]


def test_the_copies_are_small_and_hold_no_notes_of_the_camera(setup):
    notes = Image.Exif()
    notes[0x010E] = "at home"
    setup.site.answers = {
        KITCHEN.url: image(exif=notes),
        GARAGE.url: image((400, 300), "PNG", "RGBA"),
        PLAN.url: image(),
    }
    setup.read({}, {})
    pictures = [Image.open(io.BytesIO(one.data)) for one in setup.harness.questions[0].pictures]
    assert [one.size for one in pictures] == [(1024, 683), (400, 300), (1536, 1024)]
    assert not any(one.getexif() for one in pictures)
    assert pictures[1].getpixel((0, 0)) == (255, 255, 255)  # Black on nothing would be all black.
    assert setup.site.asked == [KITCHEN.url, GARAGE.url, PLAN.url]


def test_a_photo_that_we_cannot_get_costs_only_itself(setup):
    setup.site.answers = {KITCHEN.url: PageMissing("404"), GARAGE.url: b"<html>"}
    view = setup.read({"bedroom_layout": seen("Together", 1)})
    # The numbers name the photos that the model got, so the plan is number 1 here.
    assert (view.photos_shown, view.photos_missed) == (1, 0)
    assert setup.home.facts["bedroom_layout"].photo == PLAN.url
    assert in_english(setup.home.why_no_fact("kitchen_state", in_text=False)) == "no photo shows it"


def test_a_photo_that_fails_for_a_moment_comes_with_a_press(setup):
    setup.site.answers = {KITCHEN.url: SourceUnavailable("timed out")}
    setup.read({})
    view = setup.view()
    assert (view.photos_shown, view.photos_missed) == (2, 1)
    assert setup.site.asked == [
        KITCHEN.url,
        GARAGE.url,
        PLAN.url,
    ]  # The site waits for a day; a press tries again at once.
    setup.time += timedelta(days=2)
    setup.site.answers = {}
    view = setup.read({"kitchen_state": seen("New", 1)})
    assert (view.photos_shown, view.photos_missed) == (3, 0)
    assert setup.home.facts["kitchen_state"].value == "New"


def test_a_site_that_refuses_all_photos_costs_the_reading_its_photos(setup):
    setup.site.answers = {one.url: SourceBlocked("403") for one in (KITCHEN, GARAGE, PLAN)}
    view = setup.read({})
    assert (view.photos_shown, view.photos_missed) == (0, 3)
    assert in_english(setup.home.why_no_fact("kitchen_state", in_text=False)) == (
        "none of the photos that we could get shows it"
    )


def test_the_files_go_a_while_after_the_home(setup, run):
    setup.read({"kitchen_state": seen("Good", 1)})
    assert (len(setup.files), setup.view().facts[0].evidence[0].photo.startswith("/api/photos/")) == (
        3,
        True,
    )
    setup.collect(GARAGE)
    setup.photos.tidy()
    assert len(setup.files) == 2  # The photo behind a fact of the reading stays.
    run(FakeSource())
    setup.photos.tidy()
    assert len(setup.files) == 2
    setup.time += timedelta(days=400)
    setup.photos.tidy()
    assert setup.files == []


def test_no_photo_goes_out_when_the_limit_is_zero(database, setup):
    desk = photo_desk(database, setup.site, limit=0)
    shown, missed = desk.shown([KITCHEN, GARAGE, PLAN], {}, lambda: None)
    assert (shown, missed) == ([], [])


def test_the_page_gets_only_files_that_we_made(client, database):
    files = PhotoFiles(database.folder / "photos", PhotoSite())
    assert len(files.get([KITCHEN], lambda: None).photos) == 1
    (database.folder / "secret.jpg").write_bytes(b"x")
    answer = client.get(f"/api/photos/{files.name(KITCHEN.url)}")
    assert (answer.status_code, answer.headers["content-type"]) == (200, "image/jpeg")
    for name in ("no.jpg", "..%2Fsecret.jpg", "*.jpg"):
        assert client.get(f"/api/photos/{name}").status_code == 404


def test_a_home_without_a_photo_fact_says_why(setup):
    assert in_english(setup.home.why_no_fact("kitchen_state", in_text=False)) == ("the home is not read yet")
    setup.read({}, {})
    assert in_english(setup.home.why_no_fact("kitchen_state", in_text=False)) == "no photo shows it"
    assert in_english(setup.home.why_no_fact("open_kitchen")) == "not in the texts or the photos"


def test_the_page_of_a_home_has_all_photos_of_the_listing(client, database, setup):
    search = SearchStore(database).add(Search(name="Aarhus"))
    page = client.get(f"/api/searches/{search}/homes/{setup.home.id}").json()
    assert [(one["url"], one["caption"]) for one in page["photos"]] == [
        (one.url, one.caption) for one in (KITCHEN, GARAGE, PLAN)
    ]


def test_another_program_waits_for_the_same_site(database, monkeypatch):
    """Two programs get photos from one site; the site serves one of them at a time."""
    monkeypatch.setattr("boligradar.app.storage.photo_files._TURN", 0.2)
    inside, go, got = threading.Event(), threading.Event(), {}

    class HeldSite:
        def __call__(self, _: str) -> "HeldSite":
            return self

        def download(self, url: str) -> bytes:
            inside.set()
            assert go.wait(5)
            return image()

    first = PhotoFiles(database.folder / PHOTOS_FOLDER, HeldSite())

    def held() -> None:
        got["first"] = first.get([KITCHEN], lambda: None)

    thread = threading.Thread(target=held)
    thread.start()
    assert inside.wait(5)
    second = PhotoFiles(database.folder / PHOTOS_FOLDER, HeldSite())
    with pytest.raises(PhotosUnavailable):
        second.get([GARAGE], lambda: None)  # the same site as the other program holds
    go.set()
    thread.join(5)
    assert [one.photo.url for one in got["first"].photos] == [KITCHEN.url]
