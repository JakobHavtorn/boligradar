"""The tool with which the model of a question looks at the photos."""

import json

import anyio
import pytest
from mcp import Client, StdioServerParameters
from tests.app.photo_setup import GARAGE, KITCHEN, PLAN, Setup

from boligradar.app.assistant.home_tools import Refused, Shown
from boligradar.app.assistant.question_topics import Topics, tools_about
from boligradar.app.assistant.tool_server import command_for
from boligradar.app.demo.demo import InventedRoads
from boligradar.app.home_page.home_desk import HomeDesk
from boligradar.app.storage.database import Database
from boligradar.app.storage.exchange_store import About, LookUp
from boligradar.app.storage.settings import DATABASE_FILE, ModelSettings, Settings
from boligradar.search.search import Search
from boligradar.sources.base import PageMissing, SourceBlocked


@pytest.fixture
def database(tmp_path):
    return Database(tmp_path / DATABASE_FILE)  # The program looks for this name.


@pytest.fixture
def setup(database, run):
    return Setup(database, run)


@pytest.fixture
def tools(setup, database):
    return lambda limit=12: _tools(setup, database, limit)


def _tools(setup, database, limit):
    settings = Settings(model=ModelSettings(photos_per_home=limit))
    desk = HomeDesk.of(database, settings, InventedRoads(), setup.site)
    if not desk.searches.all():
        desk.searches.add(Search(name="A"))
    return tools_about(desk, About(1, setup.home.id), is_private_open=False)


def look(tools, *numbers):
    found = tools.photos(list(numbers))
    assert isinstance(found, Shown)
    return found.look()


def test_the_list_costs_no_request_and_the_model_chooses_from_it(setup, tools):
    one = tools()
    names = [
        (photo["number"], photo["kind"], photo["the_agent_calls_it"]) for photo in one.photos()["photos"]
    ]
    assert names == [(1, "photo", "Køkken"), (2, "photo", "Garage"), (3, "floor plan", "Stueplan")]
    assert setup.site.asked == []
    said, pictures = look(one, 3, 1)
    assert setup.site.asked == [PLAN.url, KITCHEN.url]
    assert [photo["number"] for photo in said["pictures_in_this_order"]] == [3, 1]
    assert len(pictures) == 2
    assert all(one.data.startswith(b"\xff\xd8") for one in pictures)


def test_a_photo_that_fails_is_named_and_the_others_keep_their_numbers(setup, tools):
    setup.site.answers[KITCHEN.url] = PageMissing("answered 404")
    said, pictures = look(tools(), 1, 2)
    assert ([one["number"] for one in said["pictures_in_this_order"]], said["not_available_now"]) == (
        [2],
        [1],
    )
    assert len(pictures) == 1


def test_the_limit_of_the_settings_holds_for_a_question(tools):
    one = tools(limit=2)
    look(one, 1, 2)
    with pytest.raises(Refused, match="0 more"):
        look(one, 3)
    assert "photos" not in tools(limit=0).all()


@pytest.mark.parametrize("numbers", [[4], [0], [1, 2, 3, 4, 5, 6, 7]])
def test_strange_numbers_are_refused(tools, numbers):
    with pytest.raises(Refused):
        tools().photos(numbers)


def test_a_site_that_refused_one_program_gets_no_request_from_another(setup, tools):
    setup.site.answers[KITCHEN.url] = SourceBlocked("answered 403")
    with pytest.raises(Refused, match="403"):
        look(tools(), 1)
    asked = len(setup.site.asked)
    with pytest.raises(Refused, match="refused us today"):
        look(tools(), 2)  # Each has files of its own, like two programs.
    assert len(setup.site.asked) == asked


def test_other_photos_make_an_answer_old_and_a_comparison_sends_no_request(setup, tools):
    used = [LookUp(tool="photos", arguments={"numbers": [1]})]
    before = tools().fingerprint(used)
    assert tools().fingerprint(used) == before
    setup.collect(GARAGE, KITCHEN)
    assert tools().fingerprint(used) != before
    assert setup.site.asked == []


def test_the_program_gives_the_pictures_after_the_text(setup, tools, database):
    look(tools(), 1)  # So the program finds the file, and sends no request.
    topic = Topics(HomeDesk.of(database, Settings(), InventedRoads()), database.folder)
    assert topic.of(About(1, 1), False).photos == (KITCHEN, GARAGE, PLAN)
    names = tuple(tools().all())
    command = command_for(database.folder, About(1, 1), names, is_private_open=False, is_demo=True).command

    async def run():
        async with Client(StdioServerParameters(command=command[0], args=list(command[1:]))) as one:
            return (await one.call_tool("photos", {"numbers": [1]})).content

    text, picture = anyio.run(run)
    assert json.loads(text.text)["pictures_in_this_order"][0]["the_agent_calls_it"] == "Køkken"
    assert (picture.type, picture.mime_type) == ("image", "image/jpeg")
