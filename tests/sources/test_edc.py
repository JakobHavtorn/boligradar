from datetime import date
from decimal import Decimal

import pytest
from tests.sources.danbolig_pages import entry, results
from tests.sources.edc_pages import (
    CASE,
    ECONOMY,
    HOME,
    LINK,
    SHOP_LINK,
    listing_page,
    shop_page,
    view,
)
from tests.sources.home_pages import sitemap

from boligradar.model import Address, ListingFields, ListingId, ListingShop, ShopFacts
from boligradar.sources.base import WrongPage
from boligradar.sources.danbolig import parse_search
from boligradar.sources.edc import Edc, parse_listing

ADDRESS = Address(street="Prøvevej 7A", postcode="8000", city="Aarhus C")
CASES = "/sitemap-cases-1.xml"
TODAY = date(2026, 12, 27)


def read(page, address=ADDRESS):
    return parse_listing(page, LINK, CASE, address, TODAY)


def without(rows, *names):
    return {name: value for name, value in rows.items() if name not in names}


class FakeClient:
    """Answers by path, and remembers what was asked."""

    def __init__(self):
        rental = "https://www.edc.dk/leje/lejlighed/8000-aarhus-c/proevevej-9/99900456/"
        self.pages = {CASES: sitemap(LINK, rental), LINK: listing_page()}
        self.asked = []

    def get(self, path):
        self.asked.append(path)
        return self.pages[path]


def ref(case=CASE, kind="Villa"):
    """danbolig's entry for the home that has this case number there."""
    [home] = parse_search(
        results(entry(1, propertyId=case, address=ADDRESS.street, isDanbolig=False, type=kind))
    ).homes
    return home


def test_danbolig_names_the_case_of_edc():
    assert ref().agent == "EDC"
    assert ref().seller_listing == ListingId(source="EDC", external_id=CASE)


@pytest.mark.parametrize("case", ["1230045", "123004567", "1230045(6)", "1230045_12300"])
def test_a_case_number_of_another_form_is_not_from_edc(case):
    assert (ref(case).agent, ref(case).seller_listing) == (None, None)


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
    assert (details.url, details.is_sold, details.problems) == (LINK, False, ())
    assert details.text == "Hus med have\n\nEt dejligt hus.\nMed garage & have på række 5:T3."


def test_a_short_text_stands_in_the_data_itself():
    assert read(listing_page(data=view(descriptionHtml="$$ kort"))).text == "Hus med have\n\n$ kort"
    assert read(listing_page(data=view(descriptionHtml="$undefined"))).text == "Hus med have"


def test_a_garage_in_the_text_or_the_photos_is_not_a_fact():
    page = listing_page()
    assert "Garage" in page
    assert "Carport" in page
    assert read(page).fields.covered_parking is None


@pytest.mark.parametrize("sold", [True, False, None])
def test_the_page_says_whether_the_home_is_sold(sold):
    assert read(listing_page(data=view(isSold=sold))).is_sold is sold


@pytest.mark.parametrize(
    ("period", "posted"),
    [("0 dage", TODAY), ("1 dag", date(2026, 12, 26)), ("1.000 dage", date(2024, 4, 1)), ("", None)],
)
def test_the_days_for_sale_give_the_posting_date(period, posted):
    details = read(listing_page(HOME | {"salesPeriod": period}))
    assert (details.fields.posted, details.problems) == (posted, ())


@pytest.mark.parametrize("nothing", ["0 kr.", "-", "", "$undefined", None])
def test_an_owner_cost_that_is_not_stated_is_unknown_and_never_zero(nothing):
    details = read(listing_page(economy=ECONOMY | {"ownerExpensesTotalMonthly": nothing}))
    assert (details.fields.owner_cost, details.problems) == (None, ())


@pytest.mark.parametrize(("answer", "has_lift"), [("Ja", True), ("Nej", False), (None, None)])
def test_an_apartment_has_a_floor_and_says_whether_it_has_a_lift(answer, has_lift):
    page = listing_page(HOME | {"elevator": answer}, data=view(address="Prøvevej 7A, st. tv, Landsby"))
    details = read(page, ADDRESS.model_copy(update={"street": "Prøvevej 7 A, st. tv."}))
    assert (details.fields.floor, details.fields.has_lift, details.problems) == (0, has_lift, ())


def test_a_row_that_the_page_leaves_out_is_unknown():
    details = read(listing_page(without(HOME, "areaLand", "yearRebuilt", "yearBuilt") | {"newRow": "1"}))
    assert (details.fields.plot_size, details.fields.rebuilt_year) == (None, None)
    [problem] = details.problems
    assert problem.facts == ("build_year",)
    details = read(listing_page(without(HOME, "yearBuilt")))
    assert (details.fields.build_year, details.problems) == (None, ())


@pytest.mark.parametrize(
    ("page", "part", "unreadable"),
    [
        (
            listing_page(economy=without(ECONOMY, "ownerExpensesTotalMonthly") | {"ownerCost": "1 kr."}),
            "ownerExpensesTotalMonthly",
            {"owner_cost"},
        ),
        (listing_page(HOME | {"areaLand": "stor"}), "plot size", {"plot_size"}),
        (listing_page(HOME | {"rooms": "mange"}), "rooms", {"rooms"}),
        (listing_page(HOME | {"salesPeriod": "3 uger"}), "posted", {"posted"}),
        (listing_page(data=view(geoCoordinates={"latitude": 56.15})), "longitude", {"longitude"}),
        (listing_page(data=view(descriptionHtml="$99")), "text", {"text"}),
        (listing_page(data=view(isSold="nej")), "isSold", set()),
    ],
)
def test_a_changed_part_costs_only_its_own_facts(page, part, unreadable):
    whole, details = read(listing_page()), read(page)
    [problem] = details.problems
    assert part in problem.part
    assert details.unreadable == unreadable
    for name in ListingFields.model_fields:
        expected = None if name in unreadable else getattr(whole.fields, name)
        assert getattr(details.fields, name) == expected
    assert details.text == (None if "text" in unreadable else whole.text)


def test_a_page_without_the_fact_tables_reports_them_once():
    details = read(listing_page(home={}, economy={}).replace("caseFactsKey", "otherKey"))
    [problem] = details.problems
    assert "facts about the home" in problem.part
    assert {"price", "owner_cost", "living_area", "posted"} <= details.unreadable
    assert details.fields.latitude == 56.15


@pytest.mark.parametrize(
    "page",
    [
        "<html><h1>Siden findes ikke</h1></html>",
        "<html><script>self.__next_f.push([1</script></html>",
        "<html><script>self.__next_f.push(oops)</script></html>",
        listing_page(data=view(caseNumber="12300457")),
        listing_page(data=view(address=None)),
        listing_page(data=view(address="Prøvevej 7B")),
        listing_page(data=view(zipCode="8200")),
    ],
)
def test_a_page_that_does_not_show_this_home_is_rejected(page):
    with pytest.raises(WrongPage):
        read(page)


def test_one_sitemap_has_all_home_types():
    client = FakeClient()
    agent = Edc(client, today=lambda: TODAY)
    assert agent.read(ref()).fields.posted == date(2026, 12, 8)
    assert agent.read(ref("12300999")) is None
    assert agent.read(ref("99900456")) is None  # a home for rent
    assert agent.read(ref(kind="Rækkehus")).url == LINK
    assert client.asked == [CASES, LINK, LINK]


def test_a_home_of_another_agent_is_never_opened():
    home = ref().model_copy(update={"seller_listing": ListingId(source="home", external_id="1")})
    client = FakeClient()
    with pytest.raises(ValueError, match="its own homes"):
        Edc(client).read(home)
    assert client.asked == []


def test_the_page_names_the_shop_that_handles_the_sale():
    assert read(listing_page()).shop == ListingShop(number=None, link=SHOP_LINK, name="EDC Prøveby")


def test_a_page_without_the_shop_costs_only_the_shop():
    details = read(listing_page(offer={"@type": "Offer"}))
    assert details.shop is None
    assert details.unreadable == {"shop"}


def test_the_page_of_the_shop_states_its_name_and_address():
    client = FakeClient()
    client.pages[SHOP_LINK] = shop_page()
    assert Edc(client).read_shop(SHOP_LINK) == ShopFacts(name="EDC Prøveby", email="1234@edc.dk")
