from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from tests.app.fake_source import AREA, listing

from boligradar.app.api import create_api
from boligradar.app.collector import Collector
from boligradar.app.home_store import HomeStore, now
from boligradar.app.settings import Settings
from boligradar.model import ListingFields


@pytest.fixture
def client(database, tmp_path):
    return TestClient(
        create_api(database, Settings(people=["Ea", "Bo"]), Collector(database, {}), tmp_path / "no-page"),
        base_url="http://localhost:8765",
    )


@pytest.fixture
def save(database):
    def save(number, **changes):
        HomeStore(database).save_ref(listing(number, **changes), AREA, now())

    return save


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
    assert result["limits"][0] == {"ruled_out": 1, "unknown": 0}
    assert sum(result["distributions"]["price"]["counts"]) == 2


def test_the_estimates_come_with_the_homes(client, save):
    save(1)
    [row] = client.post("/api/evaluate", json={"name": "All"}).json()["rows"]
    assert row["values"]["maintenance"] > 0


def test_a_home_shows_its_costs_for_the_budget_of_the_search(client, save):
    save(1, price=3_000_000)
    budget = {"cash": 600_000, "max_loan": 2_000_000}
    search_id = client.post("/api/searches", json={"name": "A", "budget": budget}).json()["id"]
    home = client.get(f"/api/searches/{search_id}/homes/1").json()
    purchase = sum(cost["amount"] for cost in home["costs"]["purchase"])
    assert home["values"]["loan"] == pytest.approx(3_000_000 + purchase - 600_000)
    assert home["costs"]["monthly_missing"] == ["Owner cost (ejerudgift)"]
    assert home["costs"]["not_counted"] == ["heating"]
    [failure] = home["failures"]
    assert failure["over_by"] == pytest.approx(home["values"]["loan"] - 2_000_000)
    assert client.get(f"/api/searches/{search_id}/homes/99").status_code == 404


def test_the_hidden_homes_come_with_the_reason(client, save):
    save(1, price=2_000_000)
    save(2, price=3_000_000)
    result = client.post("/api/evaluate?hidden=true", json=CHEAP).json()
    assert result["order"] == [2]
    assert result["rows"][0]["failures"] == [
        {"field": "price", "op": "<=", "limit": 2_500_000, "over_by": 500_000}
    ]


def test_ratings_belong_to_one_search_and_count_as_a_wish(client, save):
    save(1)
    save(2)
    rated = {"name": "A", "wishes": [{"field": "own_rating", "ideal": 2, "worst": 0}]}
    first, second = (client.post("/api/searches", json=rated).json()["id"] for _ in range(2))
    for person, rating in {"Ea": 2, "Bo": 1}.items():
        path = f"/api/searches/{first}/homes/2/ratings/{person}"
        assert client.put(path, json={"rating": rating}).status_code == 204
    home = client.get(f"/api/searches/{first}/homes/2").json()
    assert home["ratings"] == {"Ea": 2, "Bo": 1}
    assert home["values"]["own_rating"] == 1.5
    assert home["score"] == {"points": 75, "best": 75}
    assert home["score_groups"][0]["parts"] == [{"field": "own_rating", "most": 100, "points": 75}]
    rows = client.post(f"/api/evaluate?search_id={first}", json=rated).json()["rows"]
    assert {row["id"]: row["score"]["points"] for row in rows} == {1: None, 2: 75}
    assert client.get(f"/api/searches/{second}/homes/2").json()["ratings"] == {"Ea": None, "Bo": None}


def test_a_rating_can_be_taken_back_and_needs_a_person_from_the_settings(client, save):
    save(1)
    search_id = client.post("/api/searches", json={"name": "A"}).json()["id"]
    path = f"/api/searches/{search_id}/homes/1/ratings"
    client.put(f"{path}/Ea", json={"rating": 2})
    client.put(f"{path}/Ea", json={"rating": None})
    assert client.get(f"/api/searches/{search_id}/homes/1").json()["ratings"]["Ea"] is None
    assert client.put(f"{path}/Stranger", json={"rating": 2}).status_code == 404
    assert client.put(f"{path}/Ea", json={"rating": 3}).status_code == 422
    client.put(f"{path}/Ea", json={"rating": 2})
    assert client.delete(f"/api/searches/{search_id}").status_code == 204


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
