from datetime import date
from decimal import Decimal

import pytest
from tests.homes import carport, garage
from tests.sources.danbolig_pages import entry, results
from tests.sources.home_pages import (
    CASE,
    LINK,
    MISSING,
    SHOP_BRANCH_CODE,
    SHOP_LINK,
    case,
    listing_page,
    money,
    shop_page,
    sitemap,
)

from boligradar.model import Address, ListingFields, ListingId, ListingShop, ShopFacts
from boligradar.sources.base import WrongPage
from boligradar.sources.danbolig import parse_search
from boligradar.sources.home import HomeAgent, parse_listing

ADDRESS = Address(street="Prøvevej 7A", postcode="8000", city="Aarhus C")


def read(page, address=ADDRESS):
    return parse_listing(page, LINK, CASE, address)


class FakeClient:
    """Answers by path, and remembers what was asked."""

    def __init__(self):
        self.pages = {"/sitemaps/case.xml": sitemap(LINK), LINK: listing_page()}
        self.asked = []

    def get(self, path):
        self.asked.append(path)
        return self.pages[path]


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
        toilets=2,
        floors=2,
        build_year=1937,
        rebuilt_year=1965,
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
    empty = "0001-01-01T00:00:00"
    page = listing_page(case(stats__yearBuilt=empty, stats__yearRenovated=empty, listingDate=None))
    fields = read(page).fields
    assert (fields.build_year, fields.rebuilt_year, fields.posted) == (None, None, None)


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
    # The floor is a part of the address, and the page never states the others.
    never = {"floor", "bathrooms", "association_fee", "is_plot_shared", "is_for_all_year"}
    expected = {*ListingFields.model_fields, "text", "photos"} - never
    assert read(listing_page(bare)).unreadable == expected


@pytest.mark.parametrize(
    "page",
    [
        "<html><h1>Siden findes ikke</h1></html>",
        '<script id="__NUXT_DATA__">[1, 2]</script>',
        '<script id="__NUXT_DATA__">{"data": 1}</script>',
        listing_page(name="case-9990004567"),
        listing_page(case(number="9990004567")),
        listing_page(case(address__full="Prøvevej 7B, 8000 Aarhus C")),
        listing_page(case(address__full="Prøvevej 7A, 8200 Aarhus C", address__postalCode="8200")),
        listing_page(case(address__full=MISSING)),
    ],
)
def test_a_page_that_does_not_show_this_home_is_rejected(page):
    with pytest.raises(WrongPage):
        read(page)


@pytest.mark.parametrize("street", ["Prøvevej 7 A", "PRØVEVEJ 7a"])
def test_the_same_address_can_be_written_in_another_way(street):
    assert read(listing_page(), ADDRESS.model_copy(update={"street": street})).fields.rooms == 7


@pytest.mark.parametrize(
    ("full", "street", "floor"),
    [
        ("Prøvevej 7A, 2. tv., 8000 Aarhus C", "Prøvevej 7A, 2. tv", 2),
        # "address.floor" is empty for the ground floor. The site also writes extra dots and spaces.
        ("Prøvevej 7A, st. th.., Landsby, 8000   Aarhus C", "Prøvevej 7 A, st. th", 0),
    ],
)
def test_the_page_of_an_apartment_has_its_own_floor_and_door(full, street, floor):
    page = listing_page(case(address__full=full, stats__hasElevator=True, propertyCategory="Condo"))
    details = read(page, ADDRESS.model_copy(update={"street": street}))
    assert (details.fields.floor, details.fields.has_lift, details.problems) == (floor, True, ())
    for other in ("Prøvevej 7A, 2. th", "Prøvevej 7A, 1. tv"):
        with pytest.raises(WrongPage):
            read(page, ADDRESS.model_copy(update={"street": other}))


def test_the_conditions_of_the_sale_are_a_part_of_the_text():
    page = listing_page(case(salesPresentationOtherConditions="<p>Ejerforeningen har et fælleslån.</p>"))
    assert read(page).text.endswith("Ejerforeningen har et fælleslån.")


def test_the_sitemap_is_read_once_and_only_for_a_page():
    client = FakeClient()
    agent = HomeAgent(client)
    assert client.asked == []
    assert agent.read(ref()).fields.owner_cost == Decimal(2841)
    assert agent.read(ref("9990004567")) is None
    assert client.asked == ["/sitemaps/case.xml", LINK]


def test_a_home_of_another_agent_is_never_opened():
    home = ref().model_copy(update={"seller_listing": ListingId(source="danbolig", external_id="1")})
    client = FakeClient()
    with pytest.raises(ValueError, match="its own homes"):
        HomeAgent(client).read(home)
    assert client.asked == []


def test_the_page_names_the_shop_that_handles_the_sale():
    assert read(listing_page()).shop == ListingShop(
        number=SHOP_BRANCH_CODE, link=SHOP_LINK, name="home Prøveby"
    )


def test_a_page_without_the_shop_costs_only_the_shop():
    details = read(listing_page(shop=""))
    assert details.shop is None
    assert details.unreadable == {"shop"}


def test_the_page_of_the_shop_states_its_name_and_address():
    client = FakeClient()
    client.pages[SHOP_LINK] = shop_page()
    assert HomeAgent(client).read_shop(SHOP_LINK) == ShopFacts(name="home Prøveby", email="praeveby@home.dk")
