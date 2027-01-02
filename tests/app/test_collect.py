from datetime import UTC, datetime
from decimal import Decimal

import pytest
from tests.app.fake_source import FakeAgent, FakeFinder, FakeSource, listing

from boligradar.app.storage.home_store import HomeStore
from boligradar.model import (
    ListingDetails,
    ListingFields,
    MissingPage,
    Problem,
    Status,
    TextKey,
    UnreadableEntry,
    WarningKind,
)
from boligradar.sources.base import (
    PageChanged,
    PageMissing,
    SourceBlocked,
    SourceError,
    SourceUnavailable,
    WrongPage,
)


@pytest.fixture
def homes(database):
    return HomeStore(database)


@pytest.fixture
def snapshots(database):
    def snapshots():
        with database.connect() as db:
            return db.execute("SELECT count(*) FROM snapshots").fetchone()[0]

    return snapshots


def statuses(homes):
    return [home.status for home in homes.all()]


def test_only_own_listings_are_opened(run, homes):
    source = FakeSource(listing(1), listing(2, own=False))
    run(source)
    assert source.fetched == ["1"]
    own, foreign = homes.all()
    assert (own.fields.owner_cost, own.fields.price) == (Decimal(2500), Decimal(3_000_000))
    assert (foreign.fields.owner_cost, foreign.fields.price) == (None, Decimal(3_000_000))


def test_an_unchanged_listing_is_not_opened_or_stored_again(run, homes, snapshots):
    source = FakeSource(listing(1), listing(2, own=False))
    run(source)
    first = homes.all()
    run(source)
    assert source.fetched == ["1"]
    assert snapshots() == 2
    assert homes.all() == first


def test_a_changed_listing_is_opened_again_and_adds_a_snapshot(run, homes, snapshots):
    source = FakeSource(listing(1))
    run(source)
    source.homes = [listing(1, price=2_800_000)]
    run(source)
    [home] = homes.all()
    assert home.fields.price == Decimal(2_800_000)
    assert home.fields.owner_cost == Decimal(2500)
    assert home.listings[0].updated > home.listings[0].first_seen
    assert source.fetched == ["1", "1"]
    assert snapshots() == 2


def test_a_home_that_disappears_is_gone_and_can_return(run, homes, snapshots):
    source = FakeSource(listing(1), listing(2))
    run(source)
    source.homes = [listing(1)]
    assert run(source).gone == 1
    assert statuses(homes) == [Status.FOR_SALE, Status.GONE]
    source.homes = [listing(1), listing(2)]
    run(source)
    assert statuses(homes) == [Status.FOR_SALE, Status.FOR_SALE]
    assert snapshots() == 4


def test_sold_is_not_gone(run, homes):
    source = FakeSource(listing(1))
    run(source)
    source.homes = [listing(1, status=Status.SOLD), listing(2, status=Status.SOLD)]
    run(source)
    assert statuses(homes) == [Status.SOLD]
    source.homes = []
    run(source)
    assert statuses(homes) == [Status.SOLD]


@pytest.mark.parametrize(
    "error", [SourceBlocked("403"), SourceUnavailable("500"), PageChanged("the list", "data")]
)
def test_a_failed_run_marks_nothing_as_gone(run, homes, error):
    source = FakeSource(listing(1), listing(2))
    run(source)
    source.homes = [listing(1), error]
    with pytest.raises(type(error)):
        run(source)
    assert statuses(homes) == [Status.FOR_SALE, Status.FOR_SALE]


def test_far_fewer_homes_mark_nothing_as_gone_until_it_happens_twice(run, homes):
    source = FakeSource(*(listing(number) for number in range(12)))
    run(source)
    source.homes = [listing(0)]
    outcome = run(source)
    assert outcome.gone == 0
    [(warning)] = outcome.warnings
    assert (warning.kind, warning.site, warning.homes) == (WarningKind.FEWER_HOMES, "fake", ())
    assert warning.note.values == ("fake", "1", "12")
    assert run(source).gone == 11


def test_one_bad_page_gives_a_warning_and_is_tried_again(run, homes):
    source = FakeSource(listing(1), listing(2))
    source.pages["1"] = PageChanged("the page", "the price")
    [(warning)] = run(source).warnings
    assert warning.kind is WarningKind.CHANGED_PAGE
    assert warning.homes == ("Prøvevej 1, 8000",)
    assert warning.note.values == (
        "1",
        "2",
        "fake",
        "the page no longer looks as expected: the price is missing",
    )
    source.pages.clear()
    assert run(source).warnings == ()
    assert source.fetched == ["1", "2", "1"]


def test_three_bad_pages_in_a_row_stop_the_run(run):
    source = FakeSource(*(listing(number) for number in range(9)))
    source.pages = {str(number): PageChanged("the page", "the price") for number in range(9)}
    with pytest.raises(PageChanged):
        run(source)
    assert len(source.fetched) == 3


def test_a_block_while_reading_pages_stops_at_once(run):
    source = FakeSource(listing(1), listing(2))
    source.pages["1"] = SourceBlocked("429")
    with pytest.raises(SourceBlocked):
        run(source)
    assert source.fetched == ["1"]


def partial(**fields):
    """A page whose economy we could not read."""
    return ListingDetails(
        fields=ListingFields(**fields), problems=(Problem(part="the economy", facts=("owner_cost",)),)
    )


def test_a_changed_part_is_named_in_every_run_and_keeps_the_other_facts(run, homes):
    source = FakeSource(listing(1), listing(2), listing(3))
    source.pages = {"1": partial(build_year=1937), "2": partial(build_year=1950)}
    [(warning)] = run(source).warnings
    assert (warning.kind, warning.site, warning.homes) == (
        WarningKind.CHANGED_PAGE,
        "fake",
        ("Prøvevej 1, 8000", "Prøvevej 2, 8000"),
    )
    assert warning.note.values == ("fake", "the economy")
    home = homes.all()[0]
    assert (home.fields.build_year, home.fields.owner_cost, home.is_read) == (1937, None, True)
    assert home.unreadable == {"owner_cost"}
    [(warning)] = run(source).warnings
    assert (warning.kind, warning.homes) == (
        WarningKind.CHANGED_PAGE,
        ("Prøvevej 1, 8000", "Prøvevej 2, 8000"),
    )


def test_a_page_with_a_problem_is_read_again_only_for_a_reason(run, homes):
    source = FakeSource(listing(1), listing(2))
    source.pages["1"] = partial()
    run(source)
    run(source)
    assert source.fetched == ["1", "2"]
    source.homes[0] = listing(1, price=2_800_000)
    run(source)
    assert source.fetched == ["1", "2", "1"]
    source.reader_version = 2
    source.pages.clear()
    assert run(source).warnings == ()
    # A new reader can find more on every page, also on those without a problem.
    assert source.fetched == ["1", "2", "1", "1", "2"]
    run(source)
    assert len(source.fetched) == 5
    assert homes.all()[0].unreadable == frozenset()


def test_a_fact_that_we_can_no_longer_read_keeps_its_earlier_value(run, homes):
    source = FakeSource(listing(1))
    run(source)
    source.homes = [listing(1, price=2_800_000)]
    source.pages["1"] = partial()
    run(source)
    [home] = homes.all()
    assert (home.fields.price, home.fields.owner_cost) == (Decimal(2_800_000), Decimal(2500))


def test_a_home_that_cannot_be_read_is_skipped_and_never_gone(run, homes):
    source = FakeSource(listing(1), listing(2), listing(3))
    run(source)
    source.homes = [listing(1), UnreadableEntry(external_id="2", reason="the city is missing")]
    outcome = run(source)
    assert (outcome.found, outcome.gone) == (2, 1)
    [(warning)] = outcome.warnings
    assert (warning.kind, warning.site, warning.homes) == (WarningKind.UNREAD_LIST, "fake", ())
    assert warning.note.values == ("fake", "1", "the city is missing")
    assert statuses(homes) == [Status.FOR_SALE, Status.FOR_SALE, Status.GONE]


def test_a_skipped_home_without_an_id_means_that_no_home_is_gone(run, homes):
    source = FakeSource(listing(1), listing(2))
    run(source)
    source.homes = [listing(1), UnreadableEntry(external_id=None, reason="the ID is missing")]
    outcome = run(source)
    assert outcome.gone == 0
    assert [(one.kind, one.site, one.homes) for one in outcome.warnings] == [
        (WarningKind.UNREAD_LIST, "fake", ()),
        (WarningKind.UNREAD_LIST, "fake", ()),
    ]
    assert outcome.warnings[0].note.values == ("fake", "1", "the ID is missing")
    assert outcome.warnings[1].note.key is TextKey.WARN_NOT_GONE
    assert statuses(homes) == [Status.FOR_SALE, Status.FOR_SALE]


def test_a_list_in_which_no_home_can_be_read_fails(run, homes):
    source = FakeSource(listing(1))
    run(source)
    source.homes = [UnreadableEntry(external_id="1", reason="the city is missing")]
    with pytest.raises(SourceError, match="the city is missing"):
        run(source)
    assert statuses(homes) == [Status.FOR_SALE]


def chain(number, **changes):
    """A home that the index shows, and that the chain sells."""
    return listing(number, seller="chain", **changes)


def test_the_page_of_another_agent_is_a_second_listing_of_the_same_home(run, homes):
    index, agent = FakeSource(chain(1), listing(2)), FakeAgent(home_1=FakeAgent.page(price=2_900_000))
    outcome = run(index, agent)
    assert (agent.asked, index.fetched, outcome.warnings) == (["1"], ["2"], ())
    home, _ = homes.all()
    entry, page = home.listings
    assert (entry.source, entry.own, entry.url) == ("fake", False, "https://source.example/1")
    assert (page.source, page.own, page.url) == ("chain", True, "https://chain.example/a")
    assert entry.fields == chain(1).fields
    assert (home.fields.price, home.fields.owner_cost) == (Decimal(2_900_000), Decimal(1900))
    assert (home.is_read, home.seller_listing.text) == (True, "Et hus.")


def test_a_home_that_was_stored_before_the_reader_existed_gets_its_page(run, homes):
    index = FakeSource(chain(1))
    run(index)
    [home] = homes.all()
    assert (home.is_read, len(home.listings)) == (False, 1)
    run(index, FakeAgent())
    [home] = homes.all()
    assert (home.is_read, len(home.listings)) == (True, 2)


def test_the_page_of_another_agent_is_read_again_only_for_a_reason(run, homes, snapshots):
    index, agent = FakeSource(chain(1)), FakeAgent()
    run(index, agent)
    before = homes.all()
    run(index, agent)
    assert (len(agent.asked), snapshots(), homes.all() == before) == (1, 2, True)
    index.homes = [chain(1, price=2_800_000)]
    agent.pages["home_1"] = partial(price=Decimal(2_800_000))
    run(index, agent)
    assert len(agent.asked) == 2
    assert homes.all()[0].fields.owner_cost == Decimal(1900)
    agent.reader_version = 2
    run(index, agent)
    assert len(agent.asked) == 3


def test_a_home_that_returns_is_read_again(run, homes):
    index, agent = FakeSource(chain(1), listing(2)), FakeAgent()
    index_with_both = index.homes
    agent.pages["home_1"] = FakeAgent.page(is_sold=True)
    run(index, agent)
    assert homes.all()[0].status is Status.SOLD
    index.homes = [listing(2)]
    run(index, agent)
    index.homes = index_with_both
    agent.pages.clear()
    run(index, agent)
    assert (len(agent.asked), statuses(homes)) == (2, [Status.FOR_SALE, Status.FOR_SALE])


def test_a_home_without_a_page_stays_as_it_is_and_is_counted(run, homes):
    [(warning)] = run(FakeSource(chain(1), chain(2)), FakeAgent(home_1=None)).warnings
    assert (warning.kind, warning.site, warning.homes) == (
        WarningKind.NO_PAGE,
        "chain",
        ("Prøvevej 1, 8000",),
    )
    assert warning.note.values == ("chain", "1")
    first, second = homes.all()
    assert (first.is_read, first.status, first.fields) == (False, Status.FOR_SALE, chain(1).fields)
    assert second.is_read


def test_a_home_without_a_page_gets_the_mark_after_two_runs_in_a_row(run, homes):
    index, agent = FakeSource(chain(1), chain(2)), FakeAgent(home_1=None)
    run(index, agent)
    assert homes.all()[0].perhaps_gone is None  # one miss alone says nothing
    run(index, agent)
    first, second = homes.all()
    assert (first.status, first.is_read) == (Status.FOR_SALE, False)  # the mark is no status
    assert first.perhaps_gone == MissingPage(
        seller="chain", since=datetime(2026, 1, 1, tzinfo=UTC), indexes=("fake",)
    )
    assert second.perhaps_gone is None


def test_a_page_that_the_site_gives_again_ends_the_mark(run, homes):
    index, agent = FakeSource(chain(1)), FakeAgent(home_1=None)
    run(index, agent)
    run(index, agent)
    assert homes.all()[0].perhaps_gone is not None
    agent.pages["home_1"] = FakeAgent.page()
    run(index, agent)
    [home] = homes.all()
    assert (home.perhaps_gone, home.is_read, home.listings[0].misses) == (None, True, 0)


def test_a_page_that_cannot_be_read_is_no_miss(run, homes):
    index = FakeSource(chain(1), chain(2))
    agent = FakeAgent(home_1=SourceUnavailable("no answer"), home_2=None)
    run(index, agent)
    run(index, agent)
    first, second = homes.all()
    assert (first.perhaps_gone, first.listings[0].misses) == (None, 0)
    assert second.perhaps_gone is not None


def test_a_home_whose_page_was_read_gets_no_mark_even_when_the_page_goes(run, homes):
    index, agent = FakeSource(chain(1)), FakeAgent()
    run(index, agent)  # the page is read, so the home has the listing of its seller
    agent.pages["home_1"] = None
    index.homes = [chain(1, price=2_800_000)]  # the entry changes, so we read the page again
    run(index, agent)
    run(index, agent)
    [home] = homes.all()
    assert (home.listings[0].misses, home.seller_listing is not None) == (2, True)
    assert home.perhaps_gone is None


def test_a_home_that_its_seller_still_lists_gets_no_mark(run, homes):
    source = FakeSource(listing(1), listing(2))
    source.pages["1"] = None  # the seller's own site has no page, but its own result list still shows it
    run(source)
    run(source)
    first, second = homes.all()
    assert (first.listings[0].misses, first.status) == (2, Status.FOR_SALE)
    assert first.perhaps_gone is None
    assert second.perhaps_gone is None


def test_a_new_seller_starts_the_count_of_misses_again(database, save):
    store = HomeStore(database)
    save(1)
    at, later = datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 2, 1, tzinfo=UTC)
    ref = listing(1)
    store.save_miss(ref, "chain", at)
    store.save_miss(ref, "chain", later)
    [entry] = store.all()[0].listings
    assert (entry.misses, entry.first_miss, entry.missed_by) == (2, at, "chain")
    store.save_miss(ref, "other", later)
    [entry] = store.all()[0].listings
    assert (entry.misses, entry.first_miss, entry.missed_by) == (1, later, "other")


@pytest.mark.parametrize(
    ("error", "asked"), [(SourceBlocked("answered 403"), 1), (SourceUnavailable("answered 500"), 3)]
)
def test_another_agent_that_fails_leaves_the_index_complete(run, homes, error, asked):
    index = FakeSource(*(chain(number) for number in range(1, 5)), listing(5), listing(6))
    run(index)
    index.homes = index.homes[:-1]
    agent = FakeAgent(**{f"home_{number}": error for number in range(1, 5)})
    outcome = run(index, agent)
    assert (len(agent.asked), outcome.found, outcome.gone) == (asked, 5, 1)
    [(warning)] = outcome.warnings
    assert warning.kind is WarningKind.SITE_DOWN
    assert warning.site == "chain"
    assert warning.homes == tuple(f"Prøvevej {number}, 8000" for number in range(1, 5))
    assert warning.note.values == ("chain", str(error))
    assert statuses(homes) == [Status.FOR_SALE] * 5 + [Status.GONE]


def test_a_price_from_the_index_counts_while_we_cannot_read_the_page(run, homes):
    index, agent = FakeSource(chain(1)), FakeAgent()
    run(index, agent)
    index.homes = [chain(1, price=2_800_000)]
    agent.pages["home_1"] = WrongPage("another home")
    [(warning)] = run(index, agent).warnings
    assert (warning.kind, warning.site, warning.homes) == (
        WarningKind.CHANGED_PAGE,
        "chain",
        ("Prøvevej 1, 8000",),
    )
    [home] = homes.all()
    assert (home.fields.price, home.fields.owner_cost) == (Decimal(2_800_000), Decimal(1900))
    assert (home.is_read, home.status) == (False, Status.FOR_SALE)


def test_only_the_index_decides_that_a_home_is_gone(run, homes):
    index, agent = FakeSource(chain(1), chain(2)), FakeAgent()
    run(index, agent)
    index.homes = [chain(1, price=2_800_000)]
    agent.pages["home_1"] = None
    assert run(index, agent).gone == 1
    assert statuses(homes) == [Status.FOR_SALE, Status.GONE]


def test_two_entries_with_the_same_page_are_one_home(run, homes):
    index, agent = FakeSource(chain(1)), FakeAgent()
    run(index, agent)
    index.homes = [chain(1).model_copy(update={"external_id": "1b"})]
    assert run(index, agent).gone == 0
    [home] = homes.all()
    assert (len(home.listings), home.status) == (3, Status.FOR_SALE)


def unnamed(number, **changes):
    """A home of which the index does not tell who sells it."""
    return listing(number, own=False, **changes)


def test_a_home_without_a_known_agent_is_found_by_its_address(run, homes):
    index, agent = FakeSource(unnamed(1), listing(2)), FakeFinder({"Prøvevej 1": ["A7"]})
    assert run(index, agent).warnings == ()
    home, _ = homes.all()
    assert (home.fields.owner_cost, home.seller_listing.source) == (Decimal(1900), "finder")
    assert (agent.looked_for, agent.read_cases) == (["Prøvevej 1"], ["A7"])
    # The next rounds know the listing, and read its page again only for a reason.
    run(index, agent)
    assert (agent.looked_for, agent.read_cases) == (["Prøvevej 1"], ["A7"])
    index.homes = [unnamed(1, price=2_800_000), listing(2)]
    run(index, agent)
    assert (agent.looked_for, agent.read_cases) == (["Prøvevej 1"], ["A7", "A7"])
    assert agent.urls == [None, "https://chain.example/a"]


@pytest.mark.parametrize(
    "other",
    [
        FakeAgent.page(is_sold=True),
        FakeAgent.page(price=2_000_000),
        FakeAgent.page(living_area=Decimal(90)),
        FakeAgent.page(price=0).model_copy(update={"fields": ListingFields()}),
        WrongPage("another home"),
        PageMissing("answered 404"),
        None,
    ],
)
def test_only_the_same_offer_at_the_address_counts(run, homes, other):
    index, agent = FakeSource(unnamed(1)), FakeFinder({"Prøvevej 1": ["old"]}, case_old=other)
    assert run(index, agent).warnings == ()
    [home] = homes.all()
    assert (home.seller_listing, home.status) == (None, Status.FOR_SALE)
    agent.at = {"Prøvevej 1": ["old", "new"]}
    run(index, agent)
    [home] = homes.all()
    assert (home.fields.owner_cost, home.status) == (Decimal(1900), Status.FOR_SALE)


def test_a_site_that_fails_during_the_search_by_address_is_asked_once(run, homes):
    index = FakeSource(unnamed(1), unnamed(2), listing(3))
    agent = FakeFinder(SourceUnavailable("answered 500"))
    outcome = run(index, agent)
    assert (agent.looked_for, outcome.found) == (["Prøvevej 1"], 3)
    [(warning)] = outcome.warnings
    assert (warning.kind, warning.site, warning.homes) == (WarningKind.SITE_DOWN, "finder", ())
    assert warning.note.values == ("finder", "answered 500")
    assert statuses(homes) == [Status.FOR_SALE] * 3


def test_a_home_with_a_known_agent_is_not_searched_by_address(run):
    agent = FakeFinder({"Prøvevej 1": ["A7"]})
    run(FakeSource(chain(1), listing(2)), agent, FakeAgent())
    assert agent.looked_for == []


def test_only_a_home_that_changed_is_built_again(database, save):
    store = HomeStore(database)
    save(1)
    save(2)
    first, second = store.all()
    save(2, price=1)
    same, changed = store.all()
    assert same is first
    assert (changed.id, changed.fields.price) == (second.id, Decimal(1))
    assert store.all() is store.all()
