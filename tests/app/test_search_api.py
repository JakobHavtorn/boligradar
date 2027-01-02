from decimal import Decimal

from tests.app.fake_source import FakeAgent, FakeSource, listing

from boligradar.model import HomeType, ListingFields

CHEAP = {
    "name": "Cheap",
    "must": [{"field": "price", "op": "<=", "value": 2_500_000}, {"field": "rooms", "op": ">=", "value": 3}],
}


def test_a_search_can_be_added_changed_and_deleted(client):
    made = client.post("/api/searches", json=CHEAP).json()
    assert made["search"]["must"][0]["value"] == 2_500_000
    assert client.put(f"/api/searches/{made['id']}", json=CHEAP | {"name": "New name"}).status_code == 204
    [stored] = client.get("/api/searches").json()
    assert stored["search"]["name"] == "New name"
    client.delete(f"/api/searches/{made['id']}")
    assert client.get("/api/searches").json() == []
    assert client.put(f"/api/searches/{made['id']}", json=CHEAP).status_code == 404


def test_evaluating_gives_the_homes_and_what_each_limit_does(client, save):
    save(1, price=2_000_000)
    save(2, price=3_000_000)
    result = client.post("/api/evaluate", json=CHEAP).json()
    assert result["considered"] == 2
    assert result["order"] == [1]
    assert result["rows"][0]["values"]["price"] == 2_000_000
    assert result["rows"][0]["unknown"] == [{"key": "field.rooms", "values": []}]
    assert result["limits"][0] == {"ruled_out": 1, "unknown": 0}
    assert sum(result["distributions"]["price"]["counts"]) == 2


def test_a_search_can_hide_a_home_that_is_perhaps_no_longer_for_sale(client, run):
    index = FakeSource(listing(1, seller="chain"), listing(2))
    agent = FakeAgent(home_1=None)  # the site of the seller of the first home has no page for it
    run(index, agent)
    run(index, agent)
    shown = client.post("/api/evaluate", json={"name": "All"}).json()
    assert [row["perhaps_gone"] for row in shown["rows"]] == [True, False]
    assert shown["places"][0]["perhaps_gone"] is True
    hidden = client.post("/api/evaluate", json={"name": "All", "perhaps_gone": "hide"}).json()
    assert hidden["order"] == [2]
    assert all(place["perhaps_gone"] is False for place in hidden["places"])


def test_the_estimates_come_with_the_homes(client, save):
    save(1)
    [row] = client.post("/api/evaluate", json={"name": "All"}).json()["rows"]
    assert row["values"]["maintenance"] > 0


def test_the_hidden_homes_come_with_the_reason(client, save):
    save(1, price=2_000_000)
    save(2, price=3_000_000)
    result = client.post("/api/evaluate?show=hidden", json=CHEAP).json()
    assert result["order"] == [2]
    assert result["rows"][0]["failures"] == [
        {"field": "price", "op": "<=", "limit": 2_500_000, "value": 3_000_000, "is_least": False}
    ]


def test_a_choice_of_homes_leaves_out_the_other_matches(client, save):
    for id_, price in ((1, 1_000_000), (2, 1_500_000), (3, 3_000_000), (4, 2_000_000)):
        save(id_, price=price)
    result = client.post("/api/evaluate?homes_only=4&homes_only=3&homes_only=99", json=CHEAP).json()
    assert result["order"] == [4]
    assert [place["id"] for place in result["places"]] == [row["id"] for row in result["rows"]] == [4]
    assert result["considered"] == 4


def test_a_changed_home_shows_at_once(client, save):
    save(1, price=2_000_000)
    assert client.post("/api/evaluate", json=CHEAP).json()["order"] == [1]
    save(1, fields=ListingFields(price=Decimal(2_600_000)))
    assert client.post("/api/evaluate", json=CHEAP).json()["order"] == []


def test_only_the_first_rows_carry_values(client, save):
    for number in range(5):
        save(number)
    result = client.post("/api/evaluate?rows=2", json={"name": "All"}).json()
    assert (len(result["order"]), len(result["rows"])) == (5, 2)


def test_a_search_that_does_not_fit_is_refused_with_a_reason(client):
    answer = client.post("/api/searches", json={"name": "X", "must": [{"field": "sauna", "op": "="}]})
    assert answer.status_code == 422
    assert "sauna" in answer.json()["detail"]["values"][0]


def test_the_catalogue_lists_fields_and_municipalities(client):
    catalogue = client.get("/api/catalogue").json()
    assert {"price", "price_per_m2", "days_on_market"} <= {field["key"] for field in catalogue["fields"]}
    assert catalogue["municipalities"]["751"] == "Aarhus"
    # Each field carries the help that says what it measures, so that the user can choose before adding.
    for field in catalogue["fields"]:
        assert "empty" not in [part["key"] for part in field["help"]], field["key"]


def test_the_answer_counts_how_many_homes_know_each_field(client, save):
    save(1, price=2_000_000, living_area=100)
    save(2, price=3_000_000, living_area=110)
    # The living area is no part of the search, and its count is still there, for choosing a field.
    result = client.post("/api/evaluate", json=CHEAP).json()
    spread = result["distributions"]["living_area"]
    assert (sum(spread["counts"]), spread["unknown"], spread["not_applicable"]) == (2, 0, 0)


def test_the_map_gets_every_home_that_fits_also_without_a_point(client, save):
    save(1, fields=ListingFields(price=Decimal(1), latitude=55.5, longitude=9.5))
    save(2)
    reply = client.post("/api/evaluate?rows=1", json={"name": "A"}).json()
    assert len(reply["rows"]) == 1
    assert [place["id"] for place in reply["places"]] == reply["order"]
    points = {place["id"]: place["point"] for place in reply["places"]}
    assert points == {1: [9.5, 55.5], 2: None}


def test_groups_come_with_their_first_homes_and_medians(client, save):
    for number, price in enumerate([1_000_000, 2_000_000, 3_000_000, 4_000_000], 1):
        save(number, price=price)
    everything = {"name": "All", "must": [{"field": "price", "op": "<=", "value": 3_500_000}]}
    path = "/api/groups?by=price&borders=1500000&rows=1"
    first, second = client.post(path, json=everything).json()["groups"]
    assert (first["low"], first["high"], first["count"]) == (None, 1_500_000, 1)
    assert (second["low"], second["count"], second["considered"]) == (1_500_000, 2, 3)
    assert [row["id"] for row in second["rows"]] == [2]
    assert second["medians"][1] == {
        "field": "price",
        "value": None,
        "known": 2,
        "unknown": 0,
        "not_applicable": 0,
    }
    first, second = client.post(f"{path}&only=1&show=hidden", json=everything).json()["groups"]
    assert (first["rows"], [row["id"] for row in second["rows"]]) == ([], [4])


def test_a_grouping_that_makes_no_sense_is_refused(client):
    answer = client.post("/api/groups?by=energy_label&borders=1", json={"name": "All"})
    assert (answer.status_code, "only a number" in answer.json()["detail"]["values"][0]) == (422, True)


HERE = {"name": "Here", "regions": [{"name": "Town", "postcodes": ["8000"]}]}
BELOW = {
    "name": "Below",
    "must": [{"field": "price_vs_postcode", "op": "<=", "value": -5, "if_unknown": "exclude"}],
}


def test_a_comparison_follows_a_change_of_another_home(client, save):
    """The other homes count also when they do not fit the search."""
    client.post("/api/searches", json=HERE)
    for number in range(1, 7):
        save(number, price=3_000_000 if number > 1 else 2_700_000)
    result = client.post("/api/evaluate", json=BELOW).json()
    assert result["order"] == [1]
    assert result["rows"][0]["values"]["price_vs_postcode"] == -10
    assert result["rows"][0]["comparisons"]["price_vs_postcode"] == {"others": 5}
    for number in range(2, 7):
        save(number, price=2_700_000)
    assert client.post("/api/evaluate", json=BELOW).json()["order"] == []


def test_a_comparison_leaves_out_homes_that_no_search_asks_for_any_more(client, save):
    """No collection checks them again, so their price can be old."""
    for number in range(1, 7):
        save(number, home_type=HomeType.TERRACED_HOUSE if number == 6 else HomeType.HOUSE)
    search_id = client.post("/api/searches", json=HERE).json()["id"]

    def comparison():
        rows = client.post("/api/evaluate", json={"name": "All"}).json()["rows"]
        return next(row["comparisons"]["price_vs_postcode"] for row in rows if row["id"] == 1)

    assert comparison() == {"others": 5}
    client.put(f"/api/searches/{search_id}", json=HERE | {"home_types": ["house"]})
    assert comparison() == {"others": 4}
    elsewhere = {"regions": [{"name": "Town", "postcodes": ["8700"]}]}
    client.put(f"/api/searches/{search_id}", json=HERE | elsewhere)
    assert comparison() == {"others": 0}
