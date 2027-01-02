import sqlite3
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from tests.app.fake_source import AREA, FakeAgent, FakeSource, listing

from boligradar.app.collecting.collector import Collector, Visit, collect_round
from boligradar.app.collecting.combine import allow_together, combine_homes, keep_apart
from boligradar.app.collecting.coverage import coverage
from boligradar.app.collecting.look_up import Registers
from boligradar.app.collecting.source_list import Sources
from boligradar.app.storage.assessment_store import AssessmentStore, NewAssessment
from boligradar.app.storage.database import Database, migrations
from boligradar.app.storage.event_store import EventStore
from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.note_store import Notes, NoteStore
from boligradar.app.storage.run_store import RunStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.app.storage.tag_store import TagColour, TagStore
from boligradar.model import (
    DEFAULT_HOME_TYPES,
    Address,
    HomeType,
    ListingFields,
    RegisteredAddress,
    Sentence,
    Status,
    in_english,
)
from boligradar.registers.base import Found
from boligradar.search.search import Region, Search
from boligradar.sources.base import AreaNotCovered, SourceBlocked, SourceError

START = datetime(2026, 1, 1, tzinfo=UTC)


class Index(FakeSource):
    """One of two indexes. Each gives its own numbers to the homes."""

    def __init__(self, name, *homes):
        super().__init__(*homes)
        self.name = name


class World:
    """A database with two indexes, `a` and `b`. Each round is one day later."""

    def __init__(self, database):
        self.database = database
        self.a, self.b = Index("a"), Index("b")
        self.now = START
        self.homes = HomeStore(database)

    def clock(self):
        self.now += timedelta(seconds=1)
        return self.now

    def round(self, *indexes, home_types=HomeType):
        """Collect from these indexes. The others are switched off."""
        self.now += timedelta(days=1)
        sources = Sources({index.name: lambda index=index: index for index in indexes or (self.a, self.b)})
        visit = Visit(AREA, frozenset(home_types), frozenset(sources.indexes))
        found = collect_round(sources, [visit], self.database, lambda _: None, {}, self.clock)
        return [one.result for one in found]

    def events(self, after=0):
        return {
            home: [change.kind.value for change in changes]
            for home, changes in EventStore(self.database).since(after).items()
        }

    def register(self, **ids):
        """Store what the address register says, by street with "_" for a space."""
        with self.database.connect() as db:
            for street, register_id in ids.items():
                db.execute(
                    """REPLACE INTO address_lookups SELECT id, street, postcode, ?, ?, '751', 56.1, 10.2,
                        street NOT LIKE '%,%'
                    FROM homes WHERE street = ?""",
                    (self.now.isoformat(), register_id, street.replace("_", " ")),
                )
        combine_homes(self.database, self.clock)

    @property
    def statuses(self):
        return [home.status for home in self.homes.all()]


@pytest.fixture
def world(database):
    return World(database)


def entry(source, number, street="Prøvevej 1", price=3_000_000, area=120, **changes):
    address = Address(street=street, postcode="8000", city="Aarhus C")
    fields = ListingFields(price=Decimal(price), living_area=Decimal(area) if area else None)
    return listing(number, own=False, **{"source": source, "address": address, "fields": fields, **changes})


def sources_of(home):
    return [one.source for one in home.listings]


def test_the_same_address_in_two_indexes_is_one_home(world):
    world.a.homes = [entry("a", 1, "Prøve Allé 1"), entry("a", 2, "Prøvevej 2")]
    world.b.homes = [entry("b", 9, "Prøve Alle 1", price=2_900_000), entry("b", 8, "Prøvevej 3")]
    world.round()
    both, only_a, only_b = world.homes.all()
    assert (sources_of(both), sources_of(only_a), sources_of(only_b)) == (["a", "b"], ["a"], ["b"])
    # The values of both stay, and the newest index value counts.
    assert {one.fields.price for one in both.listings} == {Decimal(3_000_000), Decimal(2_900_000)}
    assert world.homes.get(3).id == 1


def test_the_register_decides_when_it_knows_both_addresses(world):
    world.a.homes = [entry("a", 1, "Prøvevej 1"), entry("a", 2, "Prøvevej 2")]
    world.b.homes = [entry("b", 1, "Prøvegade 1"), entry("b", 2, "Prøvevej 2")]
    world.round()
    assert len(world.homes.all()) == 3
    world.register(Prøvevej_1="x", Prøvegade_1="x")
    assert len(world.homes.all()) == 2
    # A new answer about one of them takes the match back.
    world.register(Prøvegade_1="y")
    assert len(world.homes.all()) == 3


def test_an_address_without_a_floor_may_be_the_same_home(world):
    world.a.homes = [entry("a", 1, "Prøvevej 1"), entry("a", 2, "Prøvevej 2"), entry("a", 3, "Prøvevej 3")]
    world.b.homes = [
        entry("b", 1, "Prøvevej 1, st."),
        entry("b", 2, "Prøvevej 2, st.", area=80),
        entry("b", 3, "Prøvevej 3B", area=None),
    ]
    world.round()
    possible = {home.address.street: home.possible_duplicates for home in world.homes.all()}
    assert possible == {
        "Prøvevej 1": (4,),
        "Prøvevej 2": (),
        "Prøvevej 3": (6,),
        "Prøvevej 1, st.": (1,),
        "Prøvevej 2, st.": (),
        "Prøvevej 3B": (3,),
    }
    world.b.homes = []
    world.round()
    assert all(not home.possible_duplicates for home in world.homes.all())


def test_two_entries_of_one_index_stay_apart_and_are_flagged(world):
    world.a.homes = [entry("a", 1), entry("a", 2)]
    world.round(world.a)
    assert [home.possible_duplicates for home in world.homes.all()] == [(2,), (1,)]


def apartment(source, number, street, **changes):
    return entry(source, number, street, home_type=HomeType.APARTMENT, **changes)


def test_two_apartments_in_one_building_are_never_one_home(world):
    world.a.homes = [apartment("a", 1, "Prøvevej 1, 1. tv"), apartment("a", 2, "Prøvevej 1, 1. th")]
    world.b.homes = [apartment("b", 1, "Prøvevej 1, 2. tv"), apartment("b", 2, "Prøvevej 1, 1. th.")]
    world.round()
    assert [sources_of(home) for home in world.homes.all()] == [["a"], ["a", "b"], ["b"]]
    assert all(not home.possible_duplicates for home in world.homes.all())


@pytest.mark.parametrize("street", ["Prøvevej 1", "Prøvevej 1, 1."])
def test_an_apartment_without_floor_or_door_is_uncertain_also_when_the_address_is_equal(world, street):
    world.a.homes, world.b.homes = [apartment("a", 1, street)], [apartment("b", 1, street)]
    world.round()
    assert [home.possible_duplicates for home in world.homes.all()] == [(2,), (1,)]
    # The living areas can tell two apartments apart.
    world.b.homes = [apartment("b", 1, street, area=60)]
    world.round()
    assert [home.possible_duplicates for home in world.homes.all()] == [(), ()]


def test_the_register_decides_whether_a_floor_without_a_door_is_one_dwelling(world):
    world.a.homes = [apartment("a", 1, "Prøvevej 1"), apartment("a", 2, "Prøvevej 2, st.")]
    world.b.homes = [apartment("b", 1, "Prøvevej 1"), apartment("b", 2, "Prøvevej 2, st.")]
    world.round()
    # Without a floor, the ID belongs to the house number, which all its apartments share.
    world.register(Prøvevej_1="entrance", **{"Prøvevej_2,_st.": "dwelling"})
    assert [sources_of(home) for home in world.homes.all()] == [["a"], ["a", "b"], ["b"]]


def test_one_case_number_in_two_indexes_is_one_home(world):
    """An index can leave out the floor, or the letter of the house."""
    world.a.homes = [
        apartment("a", 1, "Prøvevej 1, st.", case_number="123lok"),
        apartment("a", 2, "Prøvevej 1, 1.", case_number="456lok"),
        apartment("a", 3, "Prøvevej 2, 1.", case_number="789lok"),
    ]
    world.b.homes = [
        apartment("b", 1, "Prøvevej 1", case_number="456lok"),
        # Another address is never the same home, whatever the number says.
        apartment("b", 2, "Prøvevej 3, 1.", case_number="789lok"),
    ]
    world.round()
    found = {home.address.street: sources_of(home) for home in world.homes.all()}
    assert found == {
        "Prøvevej 1, st.": ["a"],
        "Prøvevej 1, 1.": ["a", "b"],
        "Prøvevej 2, 1.": ["a"],
        "Prøvevej 3, 1.": ["b"],
    }


PLOT = {"home_type": HomeType.PLOT, "area": None}


def test_a_plot_is_known_by_its_house_number_only(world):
    streets = ["Prøvevej 1", "Prøvevej", "Prøvevej, Grund 4"]
    world.a.homes = [entry("a", number, street, **PLOT) for number, street in enumerate(streets)]
    world.b.homes = [entry("b", number, street, **PLOT) for number, street in enumerate(streets)]
    world.round()
    both, *others = world.homes.all()
    assert sources_of(both) == ["a", "b"]
    assert [sources_of(one) for one in others] == [["a"], ["a"], ["b"], ["b"]]
    assert all(one.possible_duplicates for one in others)


def test_the_case_number_joins_plots_on_one_road(world):
    world.a.homes = [
        entry("a", 1, "Prøvevej", case_number="123lok", **PLOT),
        entry("a", 2, "Prøvevej", case_number="456lok", **PLOT),
    ]
    world.b.homes = [entry("b", 1, "Prøvevej", case_number="456lok", **PLOT)]
    world.round()
    assert [sources_of(one) for one in world.homes.all()] == [["a"], ["a", "b"]]


def plot(source, number, case, size):
    fields = ListingFields(price=Decimal(900_000), plot_size=Decimal(size) if size else None)
    return entry(source, number, "Prøvevej 1", home_type=HomeType.PLOT, case_number=case, fields=fields)


@pytest.mark.parametrize(
    ("first", "second", "is_one"),
    [
        (("123lok", 800), ("456lok", 800), False),
        ((None, 800), ("456lok", 1_400), False),
        (("123lok", 800), ("123lok", 801), True),  # The agents of one case can round in their own way.
        ((None, None), ("456lok", 1_400), True),
    ],
)
def test_two_plots_with_one_house_number_are_not_joined_when_they_differ(world, first, second, is_one):
    world.a.homes = [plot("a", 1, *first)]
    world.b.homes = [plot("b", 1, *second)]
    world.round()
    homes = world.homes.all()
    assert len(homes) == (1 if is_one else 2)
    assert is_one or [home.possible_duplicates for home in homes] == [(2,), (1,)]


def test_the_parts_of_a_divided_plot_are_not_mixed(world):
    world.a.homes = [plot("a", 1, "123lok", 800), plot("a", 2, "456lok", 1_400)]
    world.b.homes = [plot("b", 1, "456lok", 1_400), plot("b", 2, "123lok", 800)]
    world.round()
    sizes = [[one.fields.plot_size for one in home.listings] for home in world.homes.all()]
    assert sizes == [[800, 800], [1_400, 1_400]]


def test_a_plot_is_never_the_house_at_the_same_address(world):
    world.a.homes = [entry("a", 1, "Prøvevej 1", case_number="123lok")]
    world.b.homes = [entry("b", 1, "Prøvevej 1", case_number="123lok", **PLOT)]
    world.round()
    assert [home.possible_duplicates for home in world.homes.all()] == [(2,), (1,)]


def test_a_cooperative_home_without_a_floor_is_one_dwelling_when_the_register_says_so(world):
    share = {"home_type": HomeType.COOPERATIVE_HOME}
    world.a.homes = [entry("a", 1, "Prøvevej 1, st.", **share)]
    world.b.homes = [entry("b", 1, "Prøvevej 1, st.", **share)]
    world.round()
    assert len(world.homes.all()) == 2
    world.register(**{"Prøvevej_1,_st.": "dwelling"})
    assert len(world.homes.all()) == 1


def test_only_the_types_that_a_run_asked_for_can_be_new_or_gone(world):
    world.a.homes = [entry("a", 1), apartment("a", 2, "Prøvevej 2, st.")]
    world.round(world.a, home_types=[HomeType.HOUSE])
    # The first run with apartments brings no news of them.
    world.round(world.a)
    assert (len(world.homes.all()), world.events()) == (2, {})
    # A run without apartments says nothing about the ones that we know.
    world.round(world.a, home_types=[HomeType.HOUSE])
    assert world.statuses == [Status.FOR_SALE, Status.FOR_SALE]
    world.a.homes = [entry("a", 1)]
    world.round(world.a)
    assert world.statuses == [Status.FOR_SALE, Status.GONE]


def test_coverage_counts_the_home_types_of_the_search(world):
    world.a.homes = [entry("a", 1), apartment("a", 2, "Prøvevej 2, st.")]
    world.round(world.a, home_types=[HomeType.HOUSE, HomeType.TERRACED_HOUSE])

    def shown(*home_types):
        search = Search(name="A", home_types=home_types, regions=(Region(name="R", postcodes=("8000",)),))
        results = RunStore(world.database).results()
        [region] = coverage(search, world.homes.all(), ["a"], results)
        return region.homes, region.indexes[0].is_complete

    assert (shown(HomeType.HOUSE), shown(HomeType.APARTMENT)) == ((1, True), (0, False))
    world.round(world.a)
    assert (shown(HomeType.HOUSE), shown(*HomeType)) == ((1, True), (2, True))


def test_a_home_with_a_new_number_in_its_index_is_back_and_keeps_its_ratings(world):
    world.a.homes = [entry("a", 1)]
    world.round()
    rate(world, add_search(world), 1, "Ea", 2)
    world.a.homes = []
    world.round()
    assert world.statuses == [Status.GONE]
    world.a.homes = [entry("a", 2)]
    world.round()
    assert (world.statuses, world.events()) == ([Status.FOR_SALE], {1: ["gone", "back"]})
    assert ratings(world) == {1: 2}


def test_a_home_for_sale_long_after_a_sale_is_another_case(world):
    world.a.homes = [entry("a", 1)]
    world.round()
    world.a.homes = [entry("a", 1, status=Status.SOLD)]
    world.round()
    world.now += timedelta(days=60)
    world.a.homes = [entry("a", 2)]
    world.round()
    assert world.statuses == [Status.SOLD, Status.FOR_SALE]


def add_search(world):
    return SearchStore(world.database).add(Search(name="A"))


def ratings(world, search=1):
    return AssessmentStore(world.database).averages(search)


def rate(world, search, home, person, rating):
    AssessmentStore(world.database, world.clock).add(
        search, home, NewAssessment(person=person, rating=rating)
    )


def ratings_of(world, search, home):
    return [(one.person, one.rating) for one in AssessmentStore(world.database).of_home(search, home)]


def test_ratings_and_notes_survive_a_match_and_its_end(world):
    world.a.homes, world.b.homes = [entry("a", 1, "Prøvevej 1")], [entry("b", 1, "Prøvegade 1")]
    world.round()
    search, notes = add_search(world), NoteStore(world.database)
    rate(world, search, 1, "Ea", 2)
    rate(world, search, 2, "Ea", 0)
    rate(world, search, 2, "Bo", 1)
    notes.save(1, Notes(text="one"))
    notes.save(2, Notes(text="two"))
    world.register(Prøvevej_1="x", Prøvegade_1="x")
    # All of them stay, and the newest of each person counts.
    assert ratings_of(world, search, 1) == [("Bo", 1), ("Ea", 0), ("Ea", 2)]
    assert ratings(world, search) == {1: Decimal("0.5")}
    assert notes.get(1).text == notes.get(2).text == "one\n\ntwo"
    notes.save(1, Notes(text="one, two and three"))
    assert notes.get(1).text == "one, two and three"
    keep_apart(world.database, 2, world.clock)
    assert (notes.get(1).text, notes.get(2).text) == ("one, two and three", "two")
    assert ratings_of(world, search, 1) == [("Ea", 2)]
    assert ratings_of(world, search, 2) == [("Bo", 1), ("Ea", 0)]
    assert [home.kept_apart for home in world.homes.all()] == [(2,), (1,)]
    world.round()
    assert len(world.homes.all()) == 2
    allow_together(world.database, 1, world.clock)
    [home] = world.homes.all()
    assert (sources_of(home), notes.get(1).text) == (["a", "b"], "one, two and three")


def test_a_combined_home_has_the_tags_of_both_and_each_keeps_its_own_when_apart(world):
    world.a.homes, world.b.homes = [entry("a", 1, "Prøvevej 1")], [entry("b", 1, "Prøvegade 1")]
    world.round()
    tags = TagStore(world.database)
    [favourite] = tags.all()
    roof, garden = (tags.add(name, TagColour.GREY).id for name in ("Roof", "Garden"))
    tags.put(1, roof)
    tags.put(2, garden)
    world.register(Prøvevej_1="x", Prøvegade_1="x")
    assert tags.of_homes() == {1: [roof, garden]}
    tags.put(2, favourite.id)
    tags.take(2, garden)
    assert tags.of_homes() == {1: [favourite.id, roof]}
    keep_apart(world.database, 2, world.clock)
    assert tags.of_homes() == {1: [favourite.id, roof]}


def test_the_price_history_of_both_listings_stays(world):
    world.a.homes, world.b.homes = [entry("a", 1, "Prøvevej 1")], [entry("b", 1, "Prøvegade 1")]
    world.round()
    world.b.homes = [entry("b", 1, "Prøvegade 1", price=2_500_000)]
    world.round()
    before = world.homes.snapshots(1) | world.homes.snapshots(2)
    world.register(Prøvevej_1="x", Prøvegade_1="x")
    assert world.homes.snapshots(1) == before
    assert [len(one) for one in before.values()] == [1, 2]


def test_a_home_is_gone_when_no_index_shows_it(world):
    world.a.homes, world.b.homes = [entry("a", 1)], [entry("b", 1)]
    world.round()
    world.a.homes = []
    assert [result.gone for result in world.round()] == [0, 0]
    assert (world.statuses, world.events()) == ([Status.FOR_SALE], {})
    world.b.homes = []
    assert [result.gone for result in world.round()] == [0, 1]
    assert (world.statuses, world.events()) == ([Status.GONE], {1: ["gone"]})


def test_an_index_that_fails_ends_nothing_and_the_other_one_adds_homes(world):
    world.a.homes, world.b.homes = [entry("a", 1)], [entry("b", 1)]
    world.round()
    world.a.homes = [SourceBlocked("answered 403")]
    world.b.homes = [entry("b", 2, "Prøvevej 2")]
    failed, complete = world.round()
    assert isinstance(failed, SourceBlocked)
    assert complete.gone == 0
    assert world.statuses == [Status.FOR_SALE, Status.FOR_SALE]
    assert list(world.events().values()) == [["new"]]


def test_an_index_with_far_fewer_homes_ends_nothing(world):
    world.a.homes = [entry("a", number, f"Prøvevej {number}") for number in range(1, 13)]
    world.round()
    world.a.homes = world.a.homes[:1]
    world.b.homes = [entry("b", 1, "Prøvevej 20")]
    world.round()
    assert set(world.statuses) == {Status.FOR_SALE}


def test_a_new_home_in_both_indexes_is_one_piece_of_news(world):
    world.round()
    world.a.homes, world.b.homes = [entry("a", 1)], [entry("b", 1)]
    world.round()
    assert world.events() == {1: ["new"]}


def test_a_known_home_that_the_other_index_finds_later_is_no_news(world):
    world.a.homes = [entry("a", 1)]
    world.round()
    world.b.homes = [entry("b", 1, price=2_900_000)]
    world.round()
    assert (len(world.homes.all()), world.events()) == (1, {})


def test_switching_an_index_on_or_off_is_no_news(world):
    world.a.homes = [entry("a", 1)]
    world.b.homes = [entry("b", 1), entry("b", 2, "Prøvevej 2")]
    world.round(world.a)
    world.round()
    assert (len(world.homes.all()), world.events()) == (2, {})
    world.round(world.a)
    assert (world.statuses, world.events()) == ([Status.FOR_SALE] * 2, {})
    # It comes back with a home that is new to us only.
    world.b.homes.append(entry("b", 3, "Prøvevej 3"))
    world.round()
    assert (len(world.homes.all()), world.events()) == (3, {})
    world.b.homes.append(entry("b", 4, "Prøvevej 4"))
    world.round()
    assert list(world.events().values()) == [["new"]]


def test_an_index_that_is_off_cannot_keep_a_home_for_sale(world):
    world.a.homes, world.b.homes = [entry("a", 1)], [entry("b", 1)]
    world.round()
    world.a.homes = []
    world.round()
    assert world.statuses == [Status.FOR_SALE]
    [result] = world.round(world.a)
    assert (result.gone, world.statuses) == (1, [Status.GONE])


def test_each_index_keeps_its_own_way_to_write_the_address(world):
    world.a.homes, world.b.homes = [entry("a", 1, "Prøve Allé 1")], [entry("b", 1, "Prøve Alle 1")]
    world.round()
    world.round()
    assert world.homes.get(1).address.street == "Prøve Allé 1"
    world.a.homes = [entry("a", 1, "Prøve Allé 1A")]
    world.round()
    assert [home.address.street for home in world.homes.all()] == ["Prøve Allé 1A", "Prøve Alle 1"]


def test_an_area_that_one_index_does_not_cover_stops_nothing(world):
    world.a.homes, world.b.homes = [AreaNotCovered("no such postcode")], [entry("b", 1)]
    stopped: dict[str, SourceError] = {}
    sources = Sources({"a": lambda: world.a, "b": lambda: world.b})
    visit = Visit(AREA, frozenset(HomeType), frozenset(sources.indexes))
    list(collect_round(sources, [visit], world.database, lambda _: None, stopped, world.clock))
    assert (stopped, len(world.homes.all())) == ({}, 1)
    result = RunStore(world.database).results()["a", AREA]
    [error] = [one for one in result.message if isinstance(one, Sentence)]
    assert (result.complete, in_english(error)) == (False, "no such postcode")


def test_coverage_counts_what_each_index_shows(world):
    world.a.homes = [entry("a", 1), entry("a", 2, "Prøvevej 2"), entry("a", 3, "Prøvevej 3")]
    world.b.homes = [entry("b", 1), entry("b", 4, "Prøvevej 4")]
    world.round()
    search = Search(name="A", regions=(Region(name="R", postcodes=("8000",)), Region(name="Empty")))
    results = RunStore(world.database).results()
    region, empty = coverage(search, world.homes.all(), ["a", "b"], results)
    assert region.homes == 4
    assert [(one.source, one.homes, one.only_here, one.is_complete) for one in region.indexes] == [
        ("a", 3, 2, True),
        ("b", 2, 1, True),
    ]
    assert empty.homes == 0
    world.b.homes = [SourceBlocked("answered 403")]
    world.round()
    [region, _] = coverage(search, world.homes.all(), ["a", "b"], RunStore(world.database).results())
    assert [one.is_complete for one in region.indexes] == [True, False]


def test_the_seller_index_does_not_ask_for_a_page_that_it_has(world):
    """The chain's page names the home. Its own result list then shows the same listing."""
    world.a.homes = [entry("a", 1, seller="b")]
    world.b.homes = [entry("b", 1, seller="b")]
    world.b.pages["1"] = FakeAgent.page()
    world.round()
    assert (len(world.homes.all()), world.b.fetched) == (1, ["1"])
    world.b.homes = [entry("b", 1, seller="b", price=2_800_000)]
    world.round()
    assert world.b.fetched == ["1", "1"]


def test_the_page_shows_every_listing_and_takes_a_match_apart(client, world):
    world.a.homes, world.b.homes = [entry("a", 1)], [entry("b", 1)]
    world.round()
    client.post("/api/searches", json={"name": "A"})

    def shown(home=1):
        return client.get(f"/api/searches/1/homes/{home}").json()

    [other] = shown()["other_listings"]
    assert other["is_shown"]
    # An index has no page of its own for the home of another agent.
    assert other["url"] is None
    assert other["combined_from"] in (1, 2)
    assert client.post("/api/evaluate", json={"name": "A"}).json()["order"] == [1]
    assert client.put("/api/homes/2/apart").status_code == 204
    assert client.post("/api/evaluate", json={"name": "A"}).json()["order"] == [1, 2]
    [related] = shown(2)["related"]
    assert (related["id"], related["is_kept_apart"], shown(2)["other_listings"]) == (1, True, [])
    assert client.delete("/api/homes/2/apart").status_code == 204
    assert shown(2)["id"] == 1
    assert client.put("/api/homes/99/apart").status_code == 404
    assert client.get("/api/searches/1/coverage").json() == []
    assert client.get("/api/searches/9/coverage").status_code == 404


def test_the_migration_keeps_homes_ratings_and_notes(tmp_path):
    file = tmp_path / "old.sqlite3"
    old = sqlite3.connect(file)
    for version, sql in migrations()[:12]:
        old.executescript(f"BEGIN; {sql}; PRAGMA user_version = {version}; COMMIT;")
    old.executescript(
        """
        INSERT INTO homes VALUES (1, 'Prøvevej 1', '8000', 'Aarhus C', 'house');
        INSERT INTO listings (id, home_id, source, external_id, url, own, status, fields, list_fields,
                              first_seen, updated)
            VALUES (1, 1, 'a', '1', 'https://a.example/1', 0, 'for_sale', '{"price": "3000000"}',
                    '{"price": "3000000"}', '2025-12-01T00:00:00+00:00', '2025-12-01T00:00:00+00:00');
        INSERT INTO listing_areas VALUES (1, 'postcode:8000');
        INSERT INTO runs (source, area, started, finished, found, complete)
            VALUES ('a', 'postcode:8000', '2025-12-01T00:00:00+00:00', '2025-12-01T00:00:01+00:00', 1, 1);
        INSERT INTO searches VALUES (1, '{"name": "A"}');
        INSERT INTO ratings VALUES (1, 1, 'Ea', 2);
        INSERT INTO notes VALUES (1, '{"text": "roof"}');
        """
    )
    old.close()
    world = World(Database(file))
    assert (ratings(world), NoteStore(world.database).get(1).text) == ({1: 2}, "roof")
    # The first run of the second index brings no news, and the next run of the first one does.
    world.a.homes = [entry("a", 1), entry("a", 2, "Prøvevej 2")]
    world.b.homes = [entry("b", 1), entry("b", 3, "Prøvevej 3")]
    world.round()
    assert world.events() == {2: ["new"]}
    assert (ratings(world), len(world.homes.all())) == ({1: 2}, 3)


def test_homes_are_combined_after_the_register_has_answered(database):
    class Register:
        name, credit = "fake", "invented"

        def lookup(self, questions):
            place = RegisteredAddress(register_id="x", municipality="751", latitude=56.1, longitude=10.2)
            return [Found(place) for _ in questions]

    class Borders(Register):
        def lookup(self, questions):
            return []

    a, b = Index("a", entry("a", 1, "Prøvevej 1")), Index("b", entry("b", 1, "Prøvegade 1"))
    sources = Sources({"a": lambda: a, "b": lambda: b})
    collector = Collector(database, sources, registers=Registers(Register(), Borders()))
    collector.collect_all({AREA: DEFAULT_HOME_TYPES})
    collector.wait(5)
    assert len(HomeStore(database).all()) == 1
