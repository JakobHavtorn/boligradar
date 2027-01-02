"""The shops that listings name, the address of each, and when the page of a shop is read."""

from datetime import UTC, datetime, timedelta

from tests.app.fake_source import AREA, FakeAgent, FakeSource, listing

from boligradar.app.collecting.collect import collect
from boligradar.app.collecting.read_pages import PageReading
from boligradar.app.home_page.house_view import ListingView
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.shop_store import FRESH_FOR, ShopStore
from boligradar.model import (
    DEFAULT_HOME_TYPES,
    ListingDetails,
    ListingFields,
    ListingId,
    ListingShop,
    Problem,
    ShopFacts,
)
from boligradar.sources.base import SourceUnavailable
from boligradar.sources.contacts import contact_email

START = datetime(2026, 1, 1, tzinfo=UTC)
SHOP = ListingShop(number="1", link="/shop/1", name="Butikken")
CHAIN = ListingId(source="chain", external_id="1")


class ShopAgent(FakeAgent):
    """An agent whose pages name the shop that handles the sale, and whose site has a page per shop."""

    def __init__(self, shops, **pages):
        super().__init__(**pages)
        self.shop_pages = shops  # what the page of each shop states, by link
        self.shop_asked = []

    @staticmethod
    def page(price=3_000_000, is_sold=False, **fields):
        return FakeAgent.page(price, is_sold, **fields).model_copy(update={"shop": SHOP})

    def read_shop(self, link):
        self.shop_asked.append(link)
        page = self.shop_pages.get(link)
        if isinstance(page, Exception):
            raise page
        return page


class NumberOnlyAgent(ShopAgent):
    """An agent whose pages name the shop by its number only, without a link to its page."""

    @staticmethod
    def page(price=3_000_000, is_sold=False, **fields):
        return FakeAgent.page(price, is_sold, **fields).model_copy(
            update={"shop": ListingShop(number="2837")}
        )


class BrokenShopPartAgent(ShopAgent):
    """An agent whose page states that it could not read the part that names the shop."""

    @staticmethod
    def page(price=3_000_000, is_sold=False, **fields):
        return ShopAgent.page(price, is_sold, **fields).model_copy(
            update={
                "shop": None,
                "problems": (Problem(part="the shop of the listing", facts=("shop",)),),
            }
        )


class NoShopAgent(ShopAgent):
    """An agent whose pages name no shop, like the pages of an agent with a single office."""

    @staticmethod
    def page(price=3_000_000, is_sold=False, **fields):
        return FakeAgent.page(price, is_sold, **fields)


def collect_with_shops(database, index, reader, at=START):
    """One round of collecting, with the shops that the pages name.

    A round also reads the pages of the shops that are due, also when no listing changed.
    """
    pages = PageReading({reader.name: reader}, {}, ShopStore(database))
    collect(index, AREA, DEFAULT_HOME_TYPES, database, pages, clock=lambda: at)
    pages.read_shops_due(at)


def shops_of(database):
    with database.connect() as db:
        return db.execute("SELECT * FROM shops ORDER BY id").fetchall()


def test_a_new_shop_gets_its_page_read_once(database):
    agent = ShopAgent({SHOP.link: ShopFacts(name="Butikken", email="butik@chain.example")})
    collect_with_shops(database, FakeSource(listing(1, seller="chain")), agent)
    assert agent.shop_asked == [SHOP.link]
    [row] = shops_of(database)
    assert (row["agent"], row["key"], row["number"], row["link"], row["name"], row["email"]) == (
        "chain",
        "1",
        "1",
        "/shop/1",
        "Butikken",
        "butik@chain.example",
    )


def test_the_page_of_a_shop_is_read_again_after_90_days(database):
    agent = ShopAgent({SHOP.link: ShopFacts(name="Butikken", email="butik@chain.example")})
    source = FakeSource(listing(1, seller="chain"))
    collect_with_shops(database, source, agent)
    later = START + FRESH_FOR + timedelta(days=1)
    collect_with_shops(database, source, agent, at=later)
    assert agent.shop_asked == [SHOP.link, SHOP.link]


def test_a_fresh_shop_page_is_not_read_again(database):
    agent = ShopAgent({SHOP.link: ShopFacts(name="Butikken", email="butik@chain.example")})
    collect_with_shops(database, FakeSource(listing(1, seller="chain")), agent)
    collect_with_shops(database, FakeSource(listing(1, seller="chain")), agent, at=START + timedelta(days=10))
    assert agent.shop_asked == [SHOP.link]


def test_many_listings_of_one_shop_read_its_page_once(database):
    agent = ShopAgent({SHOP.link: ShopFacts(name="Butikken", email="butik@chain.example")})
    collect_with_shops(database, FakeSource(listing(1, seller="chain"), listing(2, seller="chain")), agent)
    assert agent.shop_asked == [SHOP.link]
    assert len(shops_of(database)) == 1


def test_a_shop_whose_page_fails_waits_for_the_next_try(database):
    agent = ShopAgent({SHOP.link: SourceUnavailable("the site is down")})
    collect_with_shops(database, FakeSource(listing(1, seller="chain")), agent)
    collect_with_shops(database, FakeSource(listing(1, seller="chain")), agent, at=START + timedelta(days=10))
    assert agent.shop_asked == [SHOP.link]  # a failed read counts as a read
    [row] = shops_of(database)
    assert row["email"] is None


def test_a_shop_without_a_link_gets_no_page_and_no_address(database):
    agent = NumberOnlyAgent({})
    collect_with_shops(database, FakeSource(listing(1, seller="chain")), agent)
    assert agent.shop_asked == []
    [row] = shops_of(database)
    assert (row["key"], row["link"], row["email"]) == ("2837", None, None)


def test_a_broken_shop_part_keeps_the_shop_that_the_page_named_before(database):
    page = ShopFacts(name="Butikken", email="butik@chain.example")
    agent = ShopAgent({SHOP.link: page})
    source = FakeSource(listing(1, seller="chain"))
    collect_with_shops(database, source, agent)
    broken = BrokenShopPartAgent({SHOP.link: page})
    source.homes = [listing(1, seller="chain", price=2_800_000)]  # the page is read again
    collect_with_shops(database, source, broken, at=START + timedelta(days=1))
    [home] = HomeStore(database).all()
    assert home.seller_listing is not None
    assert home.seller_listing.shop is not None  # the listing keeps its shop
    assert (agent.shop_asked, broken.shop_asked) == ([SHOP.link], [])


def test_a_page_that_names_no_shop_takes_the_shop_from_the_listing_away(database):
    page = ShopFacts(name="Butikken", email="butik@chain.example")
    agent = ShopAgent({SHOP.link: page})
    source = FakeSource(listing(1, seller="chain"))
    collect_with_shops(database, source, agent)
    without_shop = NoShopAgent({SHOP.link: page})
    source.homes = [listing(1, seller="chain", price=2_800_000)]  # the page is read again
    collect_with_shops(database, source, without_shop, at=START + timedelta(days=1))
    [home] = HomeStore(database).all()
    assert home.seller_listing is not None
    assert home.seller_listing.shop is None


def test_the_email_goes_to_the_shop_that_handles_the_sale(database, save):
    save(1, seller="chain")
    homes, shops, at = HomeStore(database), ShopStore(database), now()
    homes.save_details(listing(1, seller="chain"), ListingDetails(fields=ListingFields(), shop=SHOP), 1, at)
    due = shops.named_by(CHAIN, SHOP, at)
    assert due is not None
    shops.read_page(due.id, ShopFacts(name="Butikken", email="butik@chain.example"), at)
    home = homes.get(1)
    assert home is not None
    assert (ListingView.of(home).email, ListingView.of(home).shop) == ("butik@chain.example", "Butikken")


def test_an_agent_with_a_single_office_is_its_own_shop(database, save):
    save(1, seller="Byens Bolig")
    homes = HomeStore(database)
    # The pages of an agent with a single office name no shop.
    homes.save_details(listing(1, seller="Byens Bolig"), ListingDetails(fields=ListingFields()), 1, now())
    home = homes.get(1)
    assert home is not None
    view = ListingView.of(home)
    assert (view.email, view.shop) == (contact_email("Byens Bolig"), "Byens Bolig")


def test_a_shop_of_a_chain_without_an_address_gives_no_recipient(database, save):
    save(1, seller="chain")
    homes, shops, at = HomeStore(database), ShopStore(database), now()
    without_link = ListingShop(number="2837")
    details = ListingDetails(fields=ListingFields(), shop=without_link)
    homes.save_details(listing(1, seller="chain"), details, 1, at)
    assert shops.named_by(CHAIN, without_link, at) is None  # no page to read
    home = homes.get(1)
    assert home is not None
    view = ListingView.of(home)
    # The general address of the chain is the head office, and the email goes there never.
    assert (view.email, view.shop) == (None, None)
