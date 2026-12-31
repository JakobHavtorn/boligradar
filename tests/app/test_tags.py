import pytest
from tests.app.fake_source import FakeSource, listing

from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.tag_store import TagColour, TagProblem, TagStore
from boligradar.model import Status


@pytest.fixture
def tags(database):
    return TagStore(database)


def favourite_of(tags):
    [favourite] = [tag for tag in tags.all() if tag.is_favourite]
    return favourite


def test_the_favourite_exists_from_the_start_and_cannot_change_or_go(tags):
    favourite = favourite_of(tags)
    assert [tag.name for tag in tags.all()] == ["Favourite"]
    with pytest.raises(TagProblem):
        tags.change(favourite.id, "Best", TagColour.BLUE)
    with pytest.raises(TagProblem):
        tags.remove(favourite.id)
    assert tags.all() == [favourite]


def test_two_tags_cannot_have_one_name_whatever_the_case(tags):
    roof = tags.add("  Ask about   the roof ", TagColour.GREEN)
    assert roof.name == "Ask about the roof"
    tags.add("æble", TagColour.GREY)
    for taken in ("ask about the ROOF", "favourite", "ÆBLE"):
        with pytest.raises(TagProblem):
            tags.add(taken, TagColour.GREY)
    for wrong in ("", "   ", "x" * 41):
        with pytest.raises(TagProblem):
            tags.add(wrong, TagColour.GREY)
    assert tags.change(roof.id, "ASK ABOUT THE ROOF", TagColour.PINK)
    assert not tags.change(999, "Other", TagColour.PINK)
    assert [(tag.name, tag.colour) for tag in tags.all()] == [
        ("Favourite", TagColour.TEAL),
        ("ASK ABOUT THE ROOF", TagColour.PINK),
        ("æble", TagColour.GREY),
    ]


def test_a_deleted_tag_leaves_all_homes(tags, save):
    save(1)
    save(2)
    saturday = tags.add("View on Saturday", TagColour.BLUE)
    favourite = favourite_of(tags)
    for home in (1, 2):
        assert tags.put(home, saturday.id)
    tags.put(2, favourite.id)
    tags.put(2, favourite.id)
    assert tags.of_homes() == {1: [saturday.id], 2: [favourite.id, saturday.id]}
    assert [tag.homes for tag in tags.all()] == [1, 2]
    tags.remove(saturday.id)
    assert tags.of_homes() == {2: [favourite.id]}
    assert not tags.put(1, saturday.id)
    assert not tags.put(99, favourite.id)


def test_a_home_that_is_gone_keeps_its_tags(run, database, tags):
    source = FakeSource(listing(1), listing(2))
    run(source)
    favourite = favourite_of(tags)
    tags.put(2, favourite.id)
    source.homes = [listing(1)]
    run(source)
    assert [home.status for home in HomeStore(database).all()] == [Status.FOR_SALE, Status.GONE]
    assert tags.of_homes() == {2: [favourite.id]}


def test_the_page_stars_and_tags_a_home(client, save):
    save(1)
    [favourite] = client.get("/api/tags").json()["tags"]
    assert favourite == {
        "id": favourite["id"],
        "name": "Favourite",
        "colour": "teal",
        "is_favourite": True,
        "homes": 0,
    }
    made = client.post("/api/tags", json={"name": "Roof", "colour": "green"})
    assert made.status_code == 201
    roof = made.json()["id"]
    assert client.post("/api/tags", json={"name": "roof", "colour": "blue"}).status_code == 422
    assert client.post("/api/tags", json={"name": "Red", "colour": "orange"}).status_code == 422
    assert client.put(f"/api/homes/1/tags/{favourite['id']}").status_code == 204
    assert client.put(f"/api/homes/1/tags/{roof}").status_code == 204
    assert client.put("/api/homes/9/tags/1").status_code == 404
    assert client.get("/api/tags").json()["homes"] == {"1": [favourite["id"], roof]}
    assert client.delete(f"/api/homes/1/tags/{roof}").status_code == 204
    assert (
        client.put(f"/api/tags/{favourite['id']}", json={"name": "Top", "colour": "teal"}).status_code == 422
    )
    assert client.delete(f"/api/tags/{favourite['id']}").status_code == 422
    assert client.put(f"/api/tags/{roof}", json={"name": "Loft", "colour": "pink"}).status_code == 204
    assert client.put("/api/tags/999", json={"name": "Loft", "colour": "pink"}).status_code == 404
    assert client.delete(f"/api/tags/{roof}").status_code == 204
    assert [tag["name"] for tag in client.get("/api/tags").json()["tags"]] == ["Favourite"]
