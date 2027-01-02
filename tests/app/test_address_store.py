from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from boligradar.app.storage.address_store import look_up_addresses
from boligradar.app.storage.home_store import HomeStore
from boligradar.model import Address, ListingFields, RegisteredAddress, in_english
from boligradar.registers.base import Found, NotFound, Unavailable

DAY = datetime(2026, 1, 1, tzinfo=UTC)
PLACE = RegisteredAddress(register_id="a", municipality="751", latitude=56.1, longitude=10.2)


class FakeRegister:
    name, credit = "fake", "invented"

    def __init__(self, answer=None):
        self.answer = answer or Found(PLACE)
        self.asked = []

    def lookup(self, questions):
        self.asked.append([one.street for one in questions])
        return [self.answer for _ in questions]


@pytest.fixture
def homes(database):
    return HomeStore(database)


@pytest.fixture
def look_up(database):
    return lambda register, day=0: look_up_addresses(register, database, lambda: DAY + timedelta(days=day))


def test_each_home_is_looked_up_once_in_one_request(homes, save, look_up):
    save(1)
    save(2)
    register = FakeRegister()
    assert homes.get(1).address_lookup is None
    assert look_up(register) is None
    assert look_up(register, day=100) is None
    assert register.asked == [["Prøvevej 1", "Prøvevej 2"]]
    assert [home.address_lookup.found for home in homes.all()] == [PLACE, PLACE]
    assert homes.get(1).address_lookup.looked_up == DAY


def test_a_home_with_a_new_address_is_looked_up_again(homes, save, look_up):
    save(1)
    register = FakeRegister()
    look_up(register)
    save(1, address=Address(street="Prøvevej 1 A", postcode="8000", city="Aarhus C"))
    # The answer about the old address no longer counts.
    assert homes.get(1).address_lookup is None
    look_up(register)
    assert register.asked[1:] == [["Prøvevej 1 A"]]
    assert homes.get(1).address_lookup.found == PLACE


def test_an_unknown_address_is_an_answer_and_is_asked_again_after_a_month(homes, save, look_up):
    save(1)
    register = FakeRegister(NotFound())
    look_up(register)
    assert homes.get(1).address_lookup.found is None
    look_up(register, day=29)
    assert len(register.asked) == 1
    register.answer = Found(PLACE)
    look_up(register, day=31)
    assert homes.get(1).address_lookup.found == PLACE


def test_a_register_that_does_not_answer_says_nothing_about_the_home(homes, save, look_up):
    save(1)
    assert in_english(look_up(FakeRegister(Unavailable("It is down.")))) == "It is down."
    assert homes.get(1).address_lookup is None
    register = FakeRegister()
    assert look_up(register) is None
    assert register.asked == [["Prøvevej 1"]]


def test_the_position_of_the_register_is_preferred(homes, save, look_up):
    fields = ListingFields(price=Decimal(1), latitude=55.0, longitude=9.0)
    save(1, fields=fields)
    save(2)
    position = homes.get(1).position
    assert (position.latitude, position.longitude, position.source) == (55.0, 9.0, "fake")
    assert homes.get(2).position is None
    look_up(FakeRegister(NotFound()))
    assert homes.get(1).position.source == "fake"
    look_up(FakeRegister(), day=31)
    position = homes.get(1).position
    assert (position.latitude, position.longitude, position.source) == (56.1, 10.2, None)


def test_the_page_tells_the_three_answers_apart(client, homes, save, look_up):
    save(1)
    search = client.post("/api/searches", json={"name": "A"}).json()["id"]

    def shown():
        return client.get(f"/api/searches/{search}/homes/1").json()["address"]

    assert (shown()["state"], shown()["position"]) == ("not_looked_up", None)
    look_up(FakeRegister(NotFound()))
    assert (shown()["state"], shown()["municipality"]) == ("not_found", None)
    look_up(FakeRegister(), day=31)
    assert (shown()["state"], shown()["municipality"]) == ("found", "Aarhus")
    assert "Klimadatastyrelsen" in shown()["credit"]
