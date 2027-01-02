"""What differs from Nybolig. The tests of Nybolig cover the parser that both chains share."""

from datetime import date
from decimal import Decimal

import pytest
from tests.sources.danbolig_pages import entry, results
from tests.sources.estate_pages import CASE, HOME, LINK, MAP, SHOP_LINK, listing_page, shop_page
from tests.sources.home_pages import sitemap
from tests.sources.nybolig_pages import BROKER_ID

from boligradar.model import Address, HomeType, ListingFields, ListingId, ListingShop, ShopFacts
from boligradar.sources.base import WrongPage
from boligradar.sources.danbolig import parse_search
from boligradar.sources.estate import Estate

ADDRESS = Address(street="Prøvevej 7A", postcode="8000", city="Aarhus C")
SITEMAPS = {
    HomeType.HOUSE: "/sitemaps/estate/cases-villa.xml",
    HomeType.TERRACED_HOUSE: "/sitemaps/estate/cases-terracedhouse.xml",
    HomeType.APARTMENT: "/sitemaps/estate/cases-condo.xml",
    HomeType.HOLIDAY_HOME: "/sitemaps/estate/cases-vacationhousing.xml",
    HomeType.COOPERATIVE_HOME: "/sitemaps/estate/cases-housingcooperative.xml",
    HomeType.PLOT: "/sitemaps/estate/cases-allyearroundplot.xml",
}


class FakeClient:
    """Answers with the listing page or a sitemap, and remembers what was asked."""

    def __init__(self):
        self.asked = []

    def get(self, path):
        self.asked.append(path)
        return listing_page() if path == LINK else sitemap(LINK)


def read(page, address=ADDRESS):
    return Estate.parse_listing(page, LINK, CASE, address)


def ref(case="12340000567891234est"):
    """danbolig's entry for the home that has this case number there."""
    [home] = parse_search(
        results(entry(1, propertyId=case, address=ADDRESS.street, isDanbolig=False, type="Villa"))
    ).homes
    return home


def test_danbolig_names_the_case_of_estate():
    assert ref().seller_listing == ListingId(source="Estate", external_id=CASE)
    assert ref("567891234est").seller_listing is None


def test_the_page_gives_the_details():
    details = read(listing_page())
    assert details.fields == ListingFields(
        price=Decimal(2195000),
        owner_cost=Decimal(2841),
        living_area=Decimal(129),
        plot_size=Decimal(1402),
        rooms=7,
        floors=2,
        build_year=1937,
        rebuilt_year=1965,
        energy_label="D",
        latitude=56.15,
        longitude=10.2,
        posted=date(2026, 12, 8),
    )
    assert (details.url, details.problems, details.is_sold) == (LINK, (), None)
    assert details.text == "Hus med have\n\nEt dejligt hus.\nMed garage & have."


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ('<span class="case-facts__rating -rated-A2020"></span>', "A2020"),
        ('<span class="case-facts__rating -rated--"></span>', None),
        ("", None),
    ],
)
def test_the_class_of_the_picture_names_the_energy_label(value, expected):
    details = read(listing_page(HOME | {"Energim&#230;rke:": value}))
    assert (details.fields.energy_label, details.problems) == (expected, ())


@pytest.mark.parametrize(
    ("page", "part", "unreadable"),
    [
        (
            listing_page(HOME | {"Energim&#230;rke:": '<span class="case-facts__rating"></span>'}),
            "energy label",
            {"energy_label"},
        ),
        (listing_page(HOME | {"Energim&#230;rke:": "Se m&#230;rket"}), "energy label", {"energy_label"}),
        (listing_page(place=MAP.replace("data-poi", "data-place")), "map", {"latitude", "longitude"}),
        (listing_page(economy={}), "Økonomien i boligen", {"price", "technical_price", "owner_cost"}),
    ],
)
def test_a_changed_part_costs_only_its_own_facts(page, part, unreadable):
    details = read(page)
    [problem] = details.problems
    assert part in problem.part
    assert details.unreadable == unreadable
    assert details.fields.living_area == Decimal(129)


@pytest.mark.parametrize(
    ("page", "address"),
    [
        (listing_page(link=LINK + "9"), ADDRESS),
        (listing_page(link=LINK.replace("estate.dk", "nybolig.dk")), ADDRESS),
        (listing_page(), ADDRESS.model_copy(update={"street": "Prøvevej 7B"})),
    ],
)
def test_a_page_that_does_not_show_this_home_is_rejected(page, address):
    with pytest.raises(WrongPage, match="Estate's page"):
        read(page, address)


@pytest.mark.parametrize("home_type", HomeType)
def test_only_the_sitemap_of_the_home_type_is_read(home_type):
    home = ref().model_copy(update={"home_type": home_type})
    client = FakeClient()
    details = Estate(client).read(home)
    assert details is not None
    assert details.fields.owner_cost == Decimal(2841)
    assert client.asked == [SITEMAPS[home_type], LINK]


def test_the_page_names_the_shop_that_handles_the_sale():
    assert read(listing_page()).shop == ListingShop(number=BROKER_ID, link=SHOP_LINK, name="Estate Prøveby")


def test_a_page_without_the_shop_costs_only_the_shop():
    details = read(listing_page(broker=""))
    assert details.shop is None
    assert details.unreadable == {"shop"}


def test_the_page_of_the_shop_states_its_name_and_address():
    class Client:
        def get(self, path):
            return shop_page()

    assert Estate(Client()).read_shop(SHOP_LINK) == ShopFacts(name="Estate Prøveby", email="8000@estate.dk")
