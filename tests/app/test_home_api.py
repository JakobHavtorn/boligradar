from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from tests.app.fake_source import AREA, FakeAgent, FakeSource, listing

from boligradar.app.storage.home_store import HomeStore, now
from boligradar.model import HomeType, ListingDetails, ListingFields, Problem


def test_a_home_shows_its_costs_for_the_budget_of_the_search(client, save):
    save(1, price=3_000_000)
    budget = {"cash": 600_000, "max_loan": 2_000_000}
    search_id = client.post("/api/searches", json={"name": "A", "budget": budget}).json()["id"]
    home = client.get(f"/api/searches/{search_id}/homes/1").json()
    purchase = sum(cost["amount"] for cost in home["costs"]["purchase"])
    assert home["values"]["loan"] == pytest.approx(3_000_000 + purchase - 600_000)
    assert home["costs"]["monthly_missing"] == [
        {"key": "part.owner_cost", "values": []},
        {"key": "part.heating", "values": []},
    ]
    assert home["costs"]["heating_missing"] == ["heating"]
    [failure] = home["failures"]
    assert failure["value"] == home["values"]["loan"]
    assert client.get(f"/api/searches/{search_id}/homes/99").status_code == 404


def test_assessments_belong_to_one_search_and_the_newest_rating_of_each_person_counts(client, save):
    save(1)
    save(2)
    rated = {"name": "A", "wishes": [{"field": "own_rating", "ideal": 2, "worst": 0}]}
    first, second = (client.post("/api/searches", json=rated).json()["id"] for _ in range(2))
    path = f"/api/searches/{first}/homes/2/assessments"
    said = [("Ea", 0, "Too dark"), ("Bo", 1, ""), ("Ea", 2, "Bright at noon"), ("Ea", None, "Call")]
    for person, rating, text in said:
        assert client.post(path, json={"person": person, "rating": rating, "text": text}).status_code == 204
    home = client.get(f"/api/searches/{first}/homes/2").json()
    assert [(one["person"], one["text"]) for one in home["assessments"]] == [
        ("Ea", "Call"),
        ("Ea", "Bright at noon"),
        ("Bo", ""),
        ("Ea", "Too dark"),
    ]
    assert home["values"]["own_rating"] == 1.5
    assert home["score"] == {"points": 75, "best": 75}
    assert home["score_groups"][0]["parts"] == [{"field": "own_rating", "most": 100, "points": 75}]
    rows = client.post(f"/api/evaluate?search_id={first}", json=rated).json()["rows"]
    assert {row["id"]: row["score"]["points"] for row in rows} == {1: None, 2: 75}
    assert client.get(f"/api/searches/{second}/homes/2").json()["assessments"] == []


def test_an_assessment_can_change_and_go_but_never_its_person(client, save):
    save(1)
    search_id = client.post("/api/searches", json={"name": "A"}).json()["id"]
    path = f"/api/searches/{search_id}/homes/1/assessments"

    def all_of():
        return client.get(f"/api/searches/{search_id}/homes/1").json()["assessments"]

    for wrong in ({"person": " ", "rating": 1}, {"person": "Ea"}, {"person": "Ea", "rating": 3}):
        assert client.post(path, json=wrong).status_code == 422
    client.post(path, json={"person": " Guest ", "rating": 2})
    [one] = all_of()
    assert (one["person"], one["changed"]) == ("Guest", None)
    own = f"/api/assessments/{one['id']}"
    assert client.put(own, json={"rating": 1, "person": "Bo"}).status_code == 422
    assert client.put(own, json={"rating": None, "text": "Noisy"}).status_code == 204
    [changed] = all_of()
    assert (changed["person"], changed["rating"], changed["text"]) == ("Guest", None, "Noisy")
    assert (changed["written"], changed["changed"] is None) == (one["written"], False)
    assert client.delete(own).status_code == 204
    assert all_of() == []
    assert client.put(own, json={"rating": 1}).status_code == 404


def test_the_page_names_why_a_home_is_perhaps_no_longer_for_sale(client, run):
    index = FakeSource(listing(1, seller="chain"))
    agent = FakeAgent(home_1=None)  # the site of the seller has no page for the home
    run(index, agent)
    run(index, agent)
    search_id = client.post("/api/searches", json={"name": "A"}).json()["id"]
    home = client.get(f"/api/searches/{search_id}/homes/1").json()
    assert (home["status"], home["perhaps_gone"]) == ("for_sale", True)
    assert home["missing_page"]["seller"] == "chain"
    assert home["missing_page"]["since"].startswith("2026-01-01")
    assert home["missing_page"]["indexes"] == ["fake"]


def test_the_page_of_a_home_that_nobody_misses_has_no_mark(client, save):
    save(1)
    search_id = client.post("/api/searches", json={"name": "A"}).json()["id"]
    home = client.get(f"/api/searches/{search_id}/homes/1").json()
    assert (home["perhaps_gone"], home["missing_page"]) == (False, None)


def test_values_say_when_we_first_read_them(client, database):
    homes = HomeStore(database)
    first, second = datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 2, 1, tzinfo=UTC)
    details = ListingDetails(fields=ListingFields(rooms=5, posted=date(2025, 12, 1)))
    homes.save_ref(listing(1), AREA, first)
    homes.save_details(listing(1), details, 1, first)
    homes.save_ref(listing(1, price=2_900_000), AREA, second)
    search_id = client.post("/api/searches", json={"name": "A"}).json()["id"]
    home = client.get(f"/api/searches/{search_id}/homes/1").json()
    since = {key: [one["since"] for one in stated] for key, stated in home["stated"].items()}
    assert since == {
        "price": ["2026-02-01T00:00:00Z"],
        "living_area": ["2026-01-01T00:00:00Z"],
        "rooms": ["2026-01-01T00:00:00Z"],
    }
    assert [(price["since"][:10], price["price"]) for price in home["prices"]] == [
        ("2026-01-01", 3_000_000),
        ("2026-02-01", 2_900_000),
    ]
    assert home["listing"]["posted"] == "2025-12-01"
    assert (home["listing"]["source"], home["listing"]["own"]) == ("fake", True)


def test_the_maintenance_has_lines_with_reasons(client, save):
    save(1, fields=ListingFields(price=Decimal(2_000_000), living_area=Decimal(100)))
    search_id = client.post("/api/searches", json={"name": "A"}).json()["id"]
    costs = client.get(f"/api/searches/{search_id}/homes/1").json()["costs"]
    assert [line["label"] for line in costs["maintenance"]] == [
        {"key": "line.upkeep", "values": []},
        {"key": "line.age", "values": []},
    ]
    assert costs["maintenance"][0]["reason"] == {
        "key": "line.upkeep_house",
        "values": ["90", "100"],
    }
    assert costs["maintenance_missing"] == ["build_year"]


def test_an_apartment_says_what_does_not_apply_and_what_its_costs_leave_open(client, save):
    fields = ListingFields(
        price=Decimal(2_000_000), living_area=Decimal(80), plot_size=Decimal(900), floor=0, has_lift=True
    )
    save(1, home_type=HomeType.APARTMENT, fields=fields)
    search_id = client.post("/api/searches", json={"name": "A"}).json()["id"]
    home = client.get(f"/api/searches/{search_id}/homes/1").json()
    facts = {field["key"] for field in client.get("/api/catalogue").json()["fields"] if field["only_in_text"]}
    assert [key for key in home["not_applicable"] if key not in facts] == [
        "technical_price",
        "plot_price_per_m2",
        "plot_size",
        "is_for_all_year",
        "floors",
        "basement_area",
        "lake_on_plot",
        "stream_on_plot",
        "nature_share",
        "weekly_travel",
        "longest_trip",
    ]
    assert (home["values"]["plot_size"], home["values"]["floor"], home["values"]["has_lift"]) == (
        None,
        0,
        True,
    )
    assert "plot_size" not in home["stated"]
    assert home["costs"]["maintenance_missing"] == []
    assert [one["label"] for one in home["costs"]["remarks"]] == [
        {"key": "remark.fee", "values": []},
        {"key": "remark.loan", "values": []},
    ]
    assert home["address"]["is_whole_building"] is False


def test_all_searches_share_the_notes_of_a_home(client, save):
    save(1)
    notes = {"text": "Nice garden", "questions": [{"text": "How old is the roof?", "is_answered": False}]}
    assert client.put("/api/homes/1/notes", json=notes).status_code == 204
    for name in ("A", "B"):
        search_id = client.post("/api/searches", json={"name": name}).json()["id"]
        assert client.get(f"/api/searches/{search_id}/homes/1").json()["notes"] == notes
    assert client.put("/api/homes/9/notes", json=notes).status_code == 404


def test_a_home_is_read_once_its_own_page_is_stored(client, database, save):
    save(1)
    search_id = client.post("/api/searches", json={"name": "A"}).json()["id"]
    url = f"/api/searches/{search_id}/homes/1"
    assert client.get(url).json()["is_read"] is False
    HomeStore(database).save_details(listing(1), ListingDetails(fields=ListingFields()), 1, now())
    assert client.get(url).json()["is_read"] is True


def test_a_field_in_a_changed_part_is_unreadable_only_while_it_is_unknown(client, database, save):
    save(1)
    search_id = client.post("/api/searches", json={"name": "A"}).json()["id"]
    problems = (
        Problem(part="the economy", facts=("price", "owner_cost")),
        Problem(part="the facts", facts=("covered_parking", "posted")),
    )
    details = ListingDetails(fields=ListingFields(), problems=problems)
    HomeStore(database).save_details(listing(1), details, 1, now())
    home = client.get(f"/api/searches/{search_id}/homes/1").json()
    assert home["values"]["price"] == 3_000_000
    reasons = home["reasons"]
    assert "price" not in reasons
    assert [key for key, reason in reasons.items() if reason["key"] == "reason.could_not_be_read"] == [
        "owner_cost",
        "days_on_market",
        "has_covered_parking",
        "garage_area",
        "carport_area",
        "covered_parking_area",
    ]


def test_a_home_with_two_listings_shows_both_when_they_differ(client, run):
    index = FakeSource(listing(1, seller="chain"))
    run(index)
    run(index, FakeAgent(home_1=FakeAgent.page(price=2_900_000, rooms=4)))
    search_id = client.post("/api/searches", json={"name": "A"}).json()["id"]
    home = client.get(f"/api/searches/{search_id}/homes/1").json()
    first, second = "2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z"
    assert home["stated"]["price"] == [
        {"source": "chain", "value": 2_900_000, "since": second, "model_found_it_in": None},
        {"source": "fake", "value": 3_000_000, "since": first, "model_found_it_in": None},
    ]
    assert home["stated"]["living_area"] == [
        {"source": "chain", "value": 120, "since": second, "model_found_it_in": None}
    ]
    assert [(one["price"], one["source"], one["change"]) for one in home["prices"]] == [
        (3_000_000, "fake", None),
        (2_900_000, "chain", None),
    ]
    listing_view = home["listing"]
    assert (listing_view["source"], listing_view["url"]) == ("chain", "https://chain.example/a")
    assert (listing_view["own"], home["is_read"]) == (True, True)


def test_the_homes_behind_a_comparison_come_with_the_home(client, save):
    for number in range(1, 4):
        save(number, price=4_000_000 - number * 100_000)
    search_id = client.post(
        "/api/searches", json={"name": "A", "regions": [{"name": "Town", "postcodes": ["8000"]}]}
    ).json()["id"]
    home = client.get(f"/api/searches/{search_id}/homes/1").json()
    assert home["comparisons"] == {
        "price_vs_similar": {"others": 0},
        "price_vs_postcode": {"others": 2},
    }
    assert home["reasons"]["price_vs_similar"] == {"key": "reason.no_position", "values": []}
    assert home["reasons"]["price_vs_postcode"] == {
        "key": "reason.too_few_homes",
        "values": ["8000", "2"],
    }
    assert home["values"]["price_vs_postcode"] is None
    assert [other["id"] for other in home["neighbours"]["price_vs_postcode"]] == [3, 2]
    assert home["neighbours"]["price_vs_postcode"][0]["price_per_m2"] == round(3_700_000 / 120)
