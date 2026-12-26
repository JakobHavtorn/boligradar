from datetime import date
from decimal import Decimal

import pytest
from tests.homes import carport, garage
from tests.sources.danbolig_pages import entry, results
from tests.sources.home_pages import CASE, LINK, MISSING, case, listing_page, money, sitemap

from boligradar.model import Address, ListingFields, ListingId
from boligradar.sources.base import PageChanged, SourceUnavailable, WrongPage
from boligradar.sources.danbolig import parse_search
from boligradar.sources.home import HomeAgent, parse_listing, parse_sitemap

ADDRESS = Address(street="Prøvevej 7A", postcode="8000", city="Aarhus C")


def read(page, address=ADDRESS):
    return parse_listing(page, LINK, CASE, address)


class FakeClient:
    """Answers by path, and remembers what was asked."""

    def __init__(self, **pages):
        self.pages = {"/sitemaps/case.xml": sitemap(LINK), LINK: listing_page()} | pages
        self.asked = []

    def get(self, path):
        self.asked.append(path)
        page = self.pages[path]
        if isinstance(page, Exception):
            raise page
        return page


def ref(number=CASE):
    """danbolig's entry for the home with this case number at home."""
    changes = {"propertyId": f"{number}000hom", "address": ADDRESS.street, "isDanbolig": False}
    [home] = parse_search(results(entry(1, **changes))).homes
    return home


def test_danbolig_names_the_case_of_home():
    assert ref().seller_listing == ListingId(source="home", external_id=CASE)
    assert ref("12").seller_listing is None


def test_the_page_gives_the_details():
    details = read(listing_page())
    assert details.fields == ListingFields(
        price=Decimal(2195000),
        owner_cost=Decimal(2841),
        living_area=Decimal(129),
        plot_size=Decimal(1402),
        rooms=7,
        bathrooms=2,
        floors=2,
        build_year=1937,
        energy_label="D",
        latitude=56.15,
        longitude=10.2,
        posted=date(2026, 12, 8),
        covered_parking=(carport(25),),
    )
    assert (details.url, details.is_sold, details.problems) == (LINK, False, ())
    assert details.text == "Hus med have\n\nEt dejligt hus.\nMed garage & have."


@pytest.mark.parametrize("nothing", [money(0), money(None), None])
def test_an_owner_cost_that_is_not_stated_is_unknown_and_never_zero(nothing):
    details = read(listing_page(case(offer__ownerCostsTotalMonthlyAmount=nothing)))
    assert (details.fields.owner_cost, details.problems) == (None, ())
    assert details.fields.price == Decimal(2195000)


@pytest.mark.parametrize(
    ("parts", "parking"),
    [
        ({"carportArea": None}, None),
        ({"carportArea": 0, "hasGarage": False, "garageArea": 0}, None),
        ({"carportArea": None, "hasGarage": True}, (garage(),)),
        ({"garageArea": 18.5}, (garage(Decimal("18.5")), carport(25))),
    ],
)
def test_a_garage_can_be_stated_with_or_without_its_area(parts, parking):
    page = listing_page(case(**{f"stats__{name}": value for name, value in parts.items()}))
    assert read(page).fields.covered_parking == parking


def test_an_empty_date_is_unknown():
    fields = read(listing_page(case(stats__yearBuilt="0001-01-01T00:00:00", listingDate=None))).fields
    assert (fields.build_year, fields.posted) == (None, None)


def test_a_sold_home_is_sold():
    assert read(listing_page(case(isSold=True))).is_sold is True
    assert read(listing_page(case(isUnderSale=True))).is_sold is False


@pytest.mark.parametrize(
    ("path", "value", "part", "unreadable"),
    [
        ("offer__ownerCostsTotalMonthlyAmount", MISSING, "ownerCostsTotalMonthlyAmount", {"owner_cost"}),
        ("offer__cashPrice", {"value": 1}, "offer.cashPrice.amount", {"price"}),
        ("stats__plotArea", "stor", "plot size", {"plot_size"}),
        ("stats__yearBuilt", 1937, "build year", {"build_year"}),
        ("stats__hasGarage", "ja", "covered parking", {"covered_parking"}),
        ("headline", MISSING, "the text", {"text"}),
        ("isSold", MISSING, "isSold", set()),
    ],
)
def test_a_changed_part_costs_only_its_own_facts(path, value, part, unreadable):
    whole, details = read(listing_page()), read(listing_page(case(**{path: value})))
    [problem] = details.problems
    assert part in problem.part
    assert details.unreadable == unreadable
    for name in ListingFields.model_fields:
        expected = None if name in unreadable else getattr(whole.fields, name)
        assert getattr(details.fields, name) == expected
    assert details.text == (None if "text" in unreadable else whole.text)
    assert details.is_sold is (None if path == "isSold" else False)


def test_a_page_without_the_known_parts_says_so_for_every_fact():
    bare = {name: case()[name] for name in ("id", "address")}
    del bare["address"]["latitude"], bare["address"]["longitude"]
    # The page never states the number of toilets, so nothing changed there.
    assert read(listing_page(bare)).unreadable == {*ListingFields.model_fields, "text"} - {"toilets"}


@pytest.mark.parametrize(
    "page",
    [
        "<html><h1>Siden findes ikke</h1></html>",
        '<script id="__NUXT_DATA__">[1, 2]</script>',
        '<script id="__NUXT_DATA__">{"data": 1}</script>',
        listing_page(name="case-9990004567"),
        listing_page(case(number="9990004567")),
        listing_page(case(address__houseNumber="7B")),
        listing_page(case(address__postalCode="8200")),
        listing_page(case(address__road=MISSING)),
    ],
)
def test_a_page_that_does_not_show_this_home_is_rejected(page):
    with pytest.raises(WrongPage):
        read(page)


@pytest.mark.parametrize("street", ["Prøvevej 7 A", "PRØVEVEJ 7a"])
def test_the_same_address_can_be_written_in_another_way(street):
    assert read(listing_page(), ADDRESS.model_copy(update={"street": street})).fields.rooms == 7


def test_the_sitemap_gives_the_link_of_each_case():
    assert parse_sitemap(sitemap(LINK, "https://home.dk/salg/")) == {CASE: LINK}
    with pytest.raises(PageChanged, match="sitemap"):
        parse_sitemap("<html>")


def test_the_sitemap_is_read_once_and_only_for_a_page():
    client = FakeClient()
    agent = HomeAgent(client)
    assert client.asked == []
    assert agent.read(ref()).fields.owner_cost == Decimal(2841)
    assert agent.read(ref("9990004567")) is None
    assert client.asked == ["/sitemaps/case.xml", LINK]


def test_a_sitemap_that_fails_is_not_asked_for_again():
    client = FakeClient(**{"/sitemaps/case.xml": SourceUnavailable("answered 500")})
    agent = HomeAgent(client)
    for _ in range(2):
        with pytest.raises(SourceUnavailable):
            agent.read(ref())
    assert len(client.asked) == 1


def test_a_home_of_another_agent_is_never_opened():
    home = ref().model_copy(update={"seller_listing": ListingId(source="danbolig", external_id="1")})
    client = FakeClient()
    with pytest.raises(ValueError, match="its own homes"):
        HomeAgent(client).read(home)
    assert client.asked == []
