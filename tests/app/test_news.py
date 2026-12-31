import threading
import time
from decimal import Decimal

import pytest
from tests.app.fake_source import FakeAgent, FakeSource, listing

from boligradar.app.demo.demo import InventedRouter
from boligradar.model import Area, ListingDetails, ListingFields
from boligradar.sources.base import WrongPage

HERE = [{"name": "Here", "postcodes": ["8000"]}]
CHEAP = [{"field": "price", "op": "<=", "value": 2_500_000}]


@pytest.fixture
def source():
    return FakeSource(listing(1), listing(2), listing(3, price=2_000_000))


@pytest.fixture
def run(run, source):
    """Collects from the source of this file, one day later each time."""
    return lambda *agents, **options: run(source, *agents, **options)


@pytest.fixture
def add(client):
    def add(**changes):
        body = {"name": "A", "regions": HERE} | changes
        return client.post("/api/searches", json=body).json()["id"], body

    return add


@pytest.fixture
def news(client):
    """The news of a search, by home."""

    def news(search_id, body, show="matches"):
        found = client.post(f"/api/evaluate?search_id={search_id}&show={show}", json=body).json()
        rows = found["rows"] + found["gone"]
        by_home = {
            row["id"]: [(one["kind"], one["amount"]) for one in row["news"]] for row in rows if row["news"]
        }
        assert found["news"] == len(by_home)
        return by_home

    return news


def test_the_first_run_for_a_region_marks_nothing(run, add, news):
    search = add()
    run()
    assert news(*search) == {}


def test_new_homes_changed_prices_and_gone_homes_are_marked(run, add, news, source, client):
    run()
    search = add()
    source.homes = [listing(1, price=2_900_000), listing(3, price=2_000_000), listing(4)]
    run()
    assert news(*search) == {1: [("price", -100_000)], 2: [("gone", None)], 4: [("new", None)]}
    found = client.post(f"/api/evaluate?search_id={search[0]}", json=search[1]).json()
    assert (len(found["order"]), [row["id"] for row in found["gone"]]) == (3, [2])
    home = client.get(f"/api/searches/{search[0]}/homes/1").json()
    assert home["news"] == [{"kind": "price", "amount": -100_000}]


def test_a_home_that_returns_is_back_on_the_market(run, add, news, source):
    run()
    source.homes, homes = source.homes[1:], source.homes
    run()
    search = add()
    source.homes = homes
    run()
    assert news(*search) == {1: [("back", None)]}


def test_the_user_can_ask_for_the_news_only(run, add, source, client):
    run()
    search_id, body = add()
    source.homes.append(listing(4))
    run()
    found = client.post(f"/api/evaluate?search_id={search_id}&show=news", json=body).json()
    assert (found["order"], found["considered"]) == ([4], 4)


def test_marks_stay_until_the_user_has_seen_them(run, add, news, source, client):
    run()
    search = add()
    source.homes.append(listing(4))
    run()
    run()
    assert news(*search) == news(*search) == {4: [("new", None)]}
    assert client.post(f"/api/searches/{search[0]}/seen").status_code == 204
    assert news(*search) == {}
    assert client.post("/api/searches/99/seen").status_code == 404


def test_each_search_has_its_own_marks(run, add, news, source, client):
    run()
    first, second = add(), add()
    source.homes.append(listing(4))
    run()
    client.post(f"/api/searches/{first[0]}/seen")
    assert (news(*first), news(*second)) == ({}, {4: [("new", None)]})
    assert news(*add()) == {}


def test_a_changed_search_marks_nothing_and_loses_nothing(run, add, news, source, client):
    run()
    search_id, narrow = add(must=CHEAP)
    source.homes += [listing(4, price=2_400_000), listing(5)]
    run()
    assert news(search_id, narrow) == {4: [("new", None)]}
    wide = narrow | {"must": []}
    for body in (wide, narrow | {"must": [CHEAP[0] | {"value": 1_000_000}]}, wide):
        client.put(f"/api/searches/{search_id}", json=body)
    assert news(search_id, wide) == {4: [("new", None)]}


def test_a_changed_search_loses_no_news_that_waits_for_a_distance(run, add, source, client, monkeypatch):
    """A distance that is still being calculated is unknown, and then the home does not fit."""
    can_go_on, legs = threading.Event(), InventedRouter.legs

    def slow(self, *question):
        can_go_on.wait(10)
        return legs(self, *question)

    monkeypatch.setattr(InventedRouter, "legs", slow)
    run()
    near = {"field": "shop_distance", "op": "<=", "value": 50, "if_unknown": "exclude"}
    search_id, body = add(must=[near])
    place = ListingFields(price=Decimal(3_000_000), latitude=56.15, longitude=10.2)
    source.homes.append(listing(4, fields=place))
    run()
    other = body | {"must": []}
    client.put(f"/api/searches/{search_id}", json=other)
    can_go_on.set()
    question = f"/api/evaluate?search_id={search_id}&show=news"
    while client.post(question, json=other).json()["calculates"]:
        time.sleep(0.01)
    assert client.post(question, json=other).json()["order"] == [4]


def test_a_search_without_news_follows_its_changes(run, add, news, source, client):
    run()
    search_id, narrow = add(must=CHEAP)
    wide = narrow | {"must": []}
    client.put(f"/api/searches/{search_id}", json=wide)
    source.homes.append(listing(4))
    run()
    assert news(search_id, wide) == {4: [("new", None)]}


def test_a_region_that_somebody_collected_before_marks_only_later_homes(run, add, news, source):
    run(area=Area.parse("municipality:751"))
    search = add(regions=[{"name": "All", "municipalities": ["751"]}])
    assert news(*search) == {}
    source.homes.append(listing(4))
    run(area=Area.parse("municipality:751"))
    assert news(*search) == {4: [("new", None)]}


def test_a_page_that_corrects_the_list_leaves_one_change(run, add, news, source, database):
    """The list and the page of a home can state different prices in the same run."""
    run()
    search = add()
    source.homes[0] = listing(1, price=2_900_000)
    source.pages["1"] = ListingDetails(fields=ListingFields(price=Decimal(2_800_000)))
    run()
    assert news(*search) == {1: [("price", -200_000)]}
    with database.connect() as db:
        [event] = db.execute("SELECT at, kind, new_price FROM events").fetchall()
    assert tuple(event) == ("2026-01-02T00:00:00+00:00", "price", "2800000")


def test_a_home_with_two_listings_counts_once_and_gives_one_mark(run, add, news, source, client):
    agent = FakeAgent()
    source.homes = [listing(1, seller="chain")]
    run(agent)
    search_id, body = add()
    source.homes = [listing(1, seller="chain", price=2_900_000), listing(2, seller="chain")]
    agent.pages["home_1"] = FakeAgent.page(price=2_900_000)
    run(agent)
    assert news(search_id, body) == {1: [("price", -100_000)], 2: [("new", None)]}
    found = client.post(f"/api/evaluate?search_id={search_id}", json=body).json()
    assert (found["considered"], sorted(found["order"])) == (2, [1, 2])


def test_a_price_that_we_read_from_the_page_later_is_one_change(run, add, news, source, database):
    agent = FakeAgent()
    source.homes = [listing(1, seller="chain")]
    run(agent)
    search = add()
    source.homes = [listing(1, seller="chain", price=2_900_000)]
    agent.pages["home_1"] = WrongPage("another home")
    run(agent)
    agent.pages["home_1"] = FakeAgent.page(price=2_900_000)
    run(agent)
    assert news(*search) == {1: [("price", -100_000)]}
    with database.connect() as db:
        assert db.execute("SELECT count(*) FROM events").fetchone()[0] == 1


def test_another_price_on_a_page_that_is_new_to_us_is_no_news(run, add, news, source):
    source.homes = [listing(1, seller="chain")]
    run()
    search = add()
    run(FakeAgent(home_1=FakeAgent.page(price=2_900_000)))
    assert news(*search) == {}


def test_a_page_that_says_sold_takes_the_home_off_the_market(run, add, news, source):
    source.homes = [listing(1, seller="chain")]
    run()
    search = add()
    sold = FakeAgent.page(is_sold=True)
    source.homes.append(listing(2, seller="chain"))
    run(FakeAgent(home_1=sold, home_2=sold))
    assert news(*search) == {1: [("gone", None)]}
