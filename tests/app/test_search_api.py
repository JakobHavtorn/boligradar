from decimal import Decimal

from boligradar.model import ListingFields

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
    assert result["rows"][0]["unknown"] == ["Rooms"]
    assert result["limits"][0] == {"ruled_out": 1, "unknown": 0, "not_applicable": 0}
    assert sum(result["distributions"]["price"]["counts"]) == 2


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
    assert "sauna" in answer.json()["detail"]


def test_the_catalogue_lists_fields_and_municipalities(client):
    catalogue = client.get("/api/catalogue").json()
    assert {"price", "price_per_m2", "days_on_market"} <= {field["key"] for field in catalogue["fields"]}
    assert catalogue["municipalities"]["751"] == "Aarhus"


def test_the_map_gets_every_home_that_fits_also_without_a_point(client, save):
    save(1, fields=ListingFields(price=Decimal(1), latitude=55.5, longitude=9.5))
    save(2)
    reply = client.post("/api/evaluate?rows=1", json={"name": "A"}).json()
    assert len(reply["rows"]) == 1
    assert [place["id"] for place in reply["places"]] == reply["order"]
    points = {place["id"]: place["point"] for place in reply["places"]}
    assert points == {1: [9.5, 55.5], 2: None}
