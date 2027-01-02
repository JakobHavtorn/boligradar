import pytest
from tests.app.fake_source import FakeSource, listing

from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.tag_store import TagColour, TagProblem, TagStore
from boligradar.model import Status

CHEAP = {"name": "Cheap", "must": [{"field": "price", "op": "<=", "value": 2_500_000}]}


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


def tag_of(client, name="Roof") -> int:
    return int(client.post("/api/tags", json={"name": name, "colour": "green"}).json()["id"])


def test_homes_of_names_the_homes_by_the_id_that_stands_for_them(tags, save):
    save(1)
    save(2)
    roof = tags.add("Roof", TagColour.GREEN)
    assert tags.homes_of(roof.id) == []
    tags.put(2, roof.id)
    assert tags.homes_of(roof.id) == [2]
    assert tags.homes_of(999) is None


def test_a_home_that_a_limit_hides_shows_with_that_limit_when_it_has_the_tag(client, save):
    save(1, price=2_000_000)
    save(2, price=3_000_000)
    roof = tag_of(client)
    client.put(f"/api/homes/2/tags/{roof}")
    assert client.post("/api/evaluate", json=CHEAP).json()["order"] == [1]
    marked = client.post(f"/api/evaluate?tag={roof}", json=CHEAP).json()
    assert marked["order"] == [2]
    assert marked["rows"][0]["outside"] is None
    assert marked["rows"][0]["failures"] == [
        {"field": "price", "op": "<=", "limit": 2_500_000, "value": 3_000_000, "is_least": False}
    ]


def test_a_home_that_is_gone_shows_with_its_status_when_it_has_the_tag(client, run, database, tags):
    source = FakeSource(listing(1), listing(2))
    run(source)
    favourite = favourite_of(tags)
    tags.put(2, favourite.id)
    source.homes = [listing(1)]
    run(source)
    assert [home.status for home in HomeStore(database).all()] == [Status.FOR_SALE, Status.GONE]
    marked = client.post(f"/api/evaluate?tag={favourite.id}", json={"name": "All"}).json()
    assert marked["order"] == [2]
    assert marked["rows"][0]["status"] == "gone"


def test_a_home_outside_the_regions_of_the_search_shows_and_says_why(client, save):
    save(1, price=2_000_000)
    roof = tag_of(client)
    client.put(f"/api/homes/1/tags/{roof}")
    elsewhere = {"name": "Far", "regions": [{"name": "Town", "postcodes": ["8700"]}]}
    marked = client.post(f"/api/evaluate?tag={roof}", json=elsewhere).json()
    assert marked["order"] == [1]
    assert marked["rows"][0]["outside"] == "regions"
    flats = {"name": "Flats", "home_types": ["apartment"]}
    marked = client.post(f"/api/evaluate?tag={roof}", json=flats).json()
    assert marked["order"] == [1]
    assert marked["rows"][0]["outside"] == "home_type"


def test_a_tag_that_does_not_exist_is_refused(client):
    assert client.post("/api/evaluate?tag=99", json={"name": "All"}).status_code == 404


def test_sorting_by_tag_brings_the_homes_of_one_tag_together(client, save):
    for number in (1, 2, 3):
        save(number)
    roof, view = tag_of(client, "Roof"), tag_of(client, "View")
    client.put(f"/api/homes/1/tags/{roof}")
    client.put(f"/api/homes/3/tags/{roof}")
    client.put(f"/api/homes/2/tags/{view}")
    by_tag = {"name": "All", "sort": {"field": "tag"}}
    answer = client.post("/api/evaluate", json=by_tag).json()
    assert answer["order"] == [1, 3, 2]  # the two homes with "Roof", then the one with "View"
    answer = client.post("/api/evaluate", json=by_tag | {"sort": {"field": "tag", "descending": True}}).json()
    assert answer["order"] == [2, 1, 3]  # "View" before "Roof", and the homes without a tag last in both


def test_homes_can_be_grouped_by_tag(client, save):
    for number in (1, 2, 3):
        save(number)
    roof, view = tag_of(client, "Roof"), tag_of(client, "View")
    client.put(f"/api/homes/1/tags/{roof}")
    client.put(f"/api/homes/2/tags/{roof}")
    client.put(f"/api/homes/2/tags/{view}")
    groups = client.post("/api/groups?by=tag", json={"name": "All"}).json()["groups"]
    assert [(one["value"], one["count"], one["membership"]) for one in groups] == [
        ("Roof", 2, "known"),
        ("View", 1, "known"),
        (None, 1, "unknown"),  # the homes without any tag
    ]
    assert [row["id"] for row in groups[0]["rows"]] == [1, 2]
    # The refusal goes out as a key with its values, and the page writes it (m8-18).
    assert client.post("/api/groups?by=tag&borders=1", json={"name": "All"}).json()["detail"] == {
        "key": "error.cannot_group",
        "values": ["only a number has borders"],
    }
