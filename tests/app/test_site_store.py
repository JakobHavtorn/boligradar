from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Literal

import pytest
from tests.app.fake_source import AREA

from boligradar.app.storage.address_store import look_up_addresses
from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.app.storage.site_store import Checking, SiteCheck, look_up_sites
from boligradar.model import (
    Address,
    Heritage,
    HomeType,
    ListingFields,
    Parcel,
    Property,
    RegisteredAddress,
    Status,
    in_english,
)
from boligradar.registers.base import Found, NotFound, Unavailable
from boligradar.search.search import Region, Search

DAY = datetime(2026, 1, 1, tzinfo=UTC)
KINDS: list[Literal["heritage", "water"]] = ["heritage", "water"]
LISTED = Found(Heritage(is_listed=True, preservation_value=2))


class FakeAddresses:
    name, credit = "fake", "invented"
    longitude = 10.2

    def lookup(self, questions):
        return [
            Found(
                RegisteredAddress(
                    register_id="a", municipality="751", latitude=56.1, longitude=self.longitude
                )
            )
            for _ in questions
        ]


class FakePlaces:
    """Gives the same answer about every place, or the one that a test sets for a street."""

    name, credit = "fake", "invented"

    def __init__(self, answer=LISTED, **by_street):
        self.answer, self.by_street, self.asked = answer, by_street, []

    def lookup(self, questions):
        self.asked += [one.street for one in questions]
        return [self.by_street.get(one.street.replace(" ", "_"), self.answer) for one in questions]


@pytest.fixture
def homes(database):
    SearchStore(database).add(Search(name="A", regions=[Region(name="A", postcodes=[AREA.code])]))
    return HomeStore(database)


@pytest.fixture
def look_up(database):
    def look_up(*registers, day=0, addresses=True, kinds=KINDS, **options):
        clock = lambda: DAY + timedelta(days=day)  # noqa: E731
        if addresses:
            look_up_addresses(FakeAddresses(), database, clock)
        checks = [
            SiteCheck(kind, one, timedelta(days=7)) for kind, one in zip(kinds, registers, strict=False)
        ]
        return look_up_sites(checks, database, clock, **options)

    return look_up


def test_asks_once_until_the_answer_is_old(homes, save, look_up):
    save(1)
    save(2)
    places = FakePlaces()
    assert homes.get(1).surroundings.heritage is None
    assert look_up(places) is None
    look_up(places, day=7)
    assert places.asked == ["Prøvevej 1", "Prøvevej 2"]
    assert homes.get(1).surroundings.heritage.found.preservation_value == 2
    assert homes.get(1).surroundings.heritage.looked_up == DAY
    look_up(places, day=8)
    assert len(places.asked) == 4


def test_asks_only_about_homes_for_sale_that_a_search_wants_and_the_register_found(homes, save, look_up):
    save(1)
    save(1, status=Status.SOLD)
    save(2, address=Address(street="Prøvevej 2", postcode="8000", city="Aarhus C"))
    places = FakePlaces()
    look_up(places, addresses=False)
    assert places.asked == []
    look_up(places)
    assert places.asked == ["Prøvevej 2"]


def test_a_register_that_says_nothing_about_a_type_is_not_asked(database, homes, save):
    save(1, home_type=HomeType.COOPERATIVE_HOME)
    save(2)
    look_up_addresses(FakeAddresses(), database, lambda: DAY)
    register = FakePlaces()
    houses = frozenset({HomeType.HOUSE})
    look_up_sites([SiteCheck("heritage", register, timedelta(days=30), houses)], database, lambda: DAY)
    assert register.asked == ["Prøvevej 2"]


def test_no_search_means_no_question(database, save, look_up):
    save(1)
    places = FakePlaces()
    look_up(places)
    assert places.asked == []


def test_an_answer_about_an_earlier_address_does_not_count(homes, save, look_up):
    save(1)
    places = FakePlaces()
    look_up(places)
    save(1, address=Address(street="Prøvevej 1 A", postcode="8000", city="Aarhus C"))
    assert homes.get(1).surroundings.heritage is None
    look_up(places, day=1)
    assert places.asked == ["Prøvevej 1", "Prøvevej 1 A"]
    assert homes.get(1).surroundings.heritage


def test_nothing_found_is_an_answer_and_a_fault_is_not(homes, save, look_up):
    save(1)
    assert in_english(look_up(FakePlaces(Unavailable("It is down.")))) == "It is down."
    assert homes.get(1).surroundings.heritage is None
    look_up(FakePlaces(NotFound()))
    assert homes.get(1).surroundings.heritage.found is None


def test_one_home_that_fails_does_not_stop_the_others(homes, save, look_up):
    for number in range(1, 5):
        save(number)
    places = FakePlaces(Prøvevej_1=Unavailable("Not readable."))
    assert in_english(look_up(places)) == "Not readable."
    assert [homes.get(one).surroundings.heritage is None for one in range(1, 5)] == [
        True,
        False,
        False,
        False,
    ]


def test_a_service_that_is_down_is_left_alone_and_the_next_one_is_asked(homes, save, look_up):
    for number in range(1, 6):
        save(number)
    down, other = FakePlaces(Unavailable("Down.")), FakePlaces(NotFound())
    assert in_english(look_up(down, other)) == "Down."
    assert (len(down.asked), len(other.asked)) == (3, 5)


def test_stops_when_something_else_waits_and_goes_on_the_next_time(homes, save, look_up):
    for number in range(1, 4):
        save(number)
    places = FakePlaces()
    seen: list[Checking] = []
    look_up(places, report=seen.append, must_stop=lambda: len(places.asked) == 2)
    assert [tuple(one) for one in seen] == [(0, 3), (1, 3)]
    look_up(places)
    assert places.asked == ["Prøvevej 1", "Prøvevej 2", "Prøvevej 3"]


def test_the_page_tells_the_answers_apart(client, homes, save, look_up):
    save(1)

    def shown():
        return client.get("/api/searches/1/homes/1").json()["surroundings"]

    assert (shown()["can_check"], shown()["heritage"]) == (False, None)
    look_up()
    assert (shown()["can_check"], shown()["heritage"]) == (True, None)
    look_up(FakePlaces(NotFound()))
    assert shown()["heritage"]["found"] is None
    look_up(FakePlaces(), day=8)
    assert shown()["heritage"]["found"] == {"is_listed": True, "preservation_value": 2}
    assert "Slots- og Kulturstyrelsen" in shown()["heritage"]["credit"]


def test_the_register_fills_what_no_listing_states_and_stands_beside_the_rest(client, homes, save, look_up):
    parcel = Parcel(number="1a", district="Prøveby", area=Decimal(640))
    land = Property(number=7, land_number=7, has_own_land=True, parcels=(parcel,))
    register = FakePlaces(Found(land))
    save(1, fields=ListingFields(plot_size=None))
    save(2, fields=ListingFields(plot_size=Decimal(700)))
    look_up(register, kinds=["property"])

    def shown(number):
        home = client.get(f"/api/searches/1/homes/{number}").json()
        stated = [(one["source"], one["value"]) for one in home["stated"]["plot_size"]]
        return home["values"]["plot_size"], stated

    assert shown(1) == (640, [("Matriklen", 640)])
    assert shown(2) == (700, [("fake", 700), ("Matriklen", 640)])
