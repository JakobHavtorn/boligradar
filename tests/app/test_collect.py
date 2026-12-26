from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import count

import pytest
from tests.app.fake_source import AREA, FakeSource, listing

from boligradar.app.collect import collect
from boligradar.app.home_store import HomeStore
from boligradar.model import ListingDetails, ListingFields, Problem, Status, UnreadableEntry
from boligradar.sources.base import PageChanged, SourceBlocked, SourceError, SourceUnavailable


@pytest.fixture
def run(database):
    """Collects from a source, one day later each time."""
    days = count()

    def run(source):
        at = datetime(2026, 1, 1, tzinfo=UTC) + timedelta(days=next(days))
        return collect(source, AREA, database, clock=lambda: at)

    return run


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
    assert home.updated > home.first_seen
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
    assert "12 last time" in outcome.warning
    assert run(source).gone == 11


def test_one_bad_page_gives_a_warning_and_is_tried_again(run, homes):
    source = FakeSource(listing(1), listing(2))
    source.pages["1"] = PageChanged("the page", "the price")
    warning = run(source).warning
    assert warning.startswith("1 of 2 homes may lack details")
    assert homes.all()[0].address.street in warning
    assert homes.all()[1].address.street not in warning
    assert "the price" in warning
    source.pages.clear()
    assert run(source).warning is None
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
    assert "the economy (2 homes)" in run(source).warning
    home = homes.all()[0]
    assert (home.fields.build_year, home.fields.owner_cost, home.is_read) == (1937, None, True)
    assert home.unreadable == {"owner_cost"}
    assert "the economy (2 homes)" in run(source).warning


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
    assert run(source).warning is None
    assert source.fetched == ["1", "2", "1", "1"]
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
    assert "1 home that we could not read: the city is missing" in outcome.warning
    assert statuses(homes) == [Status.FOR_SALE, Status.FOR_SALE, Status.GONE]


def test_a_skipped_home_without_an_id_means_that_no_home_is_gone(run, homes):
    source = FakeSource(listing(1), listing(2))
    run(source)
    source.homes = [listing(1), UnreadableEntry(external_id=None, reason="the ID is missing")]
    outcome = run(source)
    assert outcome.gone == 0
    assert "No home is marked as gone" in outcome.warning
    assert statuses(homes) == [Status.FOR_SALE, Status.FOR_SALE]


def test_a_list_in_which_no_home_can_be_read_fails(run, homes):
    source = FakeSource(listing(1))
    run(source)
    source.homes = [UnreadableEntry(external_id="1", reason="the city is missing")]
    with pytest.raises(SourceError, match="the city is missing"):
        run(source)
    assert statuses(homes) == [Status.FOR_SALE]
