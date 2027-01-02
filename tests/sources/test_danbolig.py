import json
from datetime import date
from decimal import Decimal

import pytest
from tests.homes import carport, garage
from tests.sources.danbolig_pages import (
    FACTS,
    GALLERY,
    GALLERY_PHOTOS,
    PROMOTION,
    SHOP_LINK,
    SHOP_NAME,
    SHOP_NUMBER,
    URL,
    employee_card,
    entry,
    foreign_entry,
    listing_page,
    results,
    shop_page,
)

from boligradar.model import (
    Address,
    Area,
    AreaKind,
    HomeType,
    ListingFields,
    ListingId,
    ListingRef,
    ListingShop,
    ShopFacts,
    Status,
    UnreadableEntry,
)
from boligradar.sources.base import PageChanged, SourceError, WrongPage
from boligradar.sources.danbolig import Danbolig, parse_listing, parse_search

AARHUS = Area(kind=AreaKind.MUNICIPALITY, code="751")
ALL_TYPES = set(HomeType)


def read(page, url=URL):
    return parse_listing(page, url)


class FakeClient:
    """Answers each search page in turn, and remembers what was asked."""

    def __init__(self, *pages):
        self.pages = list(pages)
        self.asked = []

    def post(self, path, body):
        self.asked.append(body)
        return self.pages.pop(0)

    def get(self, path):
        self.asked.append(path)
        return self.pages.pop(0)


def test_the_result_list_gives_the_basic_fields():
    [home] = parse_search(results(entry(1), PROMOTION)).homes
    assert home.address.street == "Prøvevej 1"
    assert home.address.postcode == "8000"
    assert home.home_type is HomeType.HOUSE
    assert home.url == "https://danbolig.dk/bolig/aarhus/8000/villa/0550000001-055/"
    assert (home.fields.price, home.fields.living_area) == (Decimal(2195000), Decimal(129))
    assert (home.fields.rooms, home.fields.energy_label) == (7, "D")


def test_another_agents_home_has_the_same_fields_and_the_agents_name():
    [home] = parse_search(results(foreign_entry(1))).homes
    assert not home.own
    assert home.agent == "home"
    assert home.fields.rooms == 7


def test_an_unknown_agent_stays_unknown():
    [home] = parse_search(results(entry(1, isDanbolig=False, propertyId="123"))).homes
    assert home.agent is None


def test_only_types_that_we_know_are_kept_but_all_are_counted():
    page = parse_search(
        results(
            entry(1),
            entry(2, type="Landbrug"),
            entry(3, type="Rækkehus"),
            entry(4, type="Villa / Fritidsbolig"),
        )
    )
    assert [home.home_type for home in page.homes] == [
        HomeType.HOUSE,
        HomeType.TERRACED_HOUSE,
        HomeType.HOUSE,
    ]
    assert page.shown == 4


@pytest.mark.parametrize("kind", ["Lejlighed", "Villalejlighed", "Villalejlighed / Lejlighed"])
@pytest.mark.parametrize(
    ("street", "floor"),
    [("Prøvevej 7A, 2. tv.", 2), ("Prøvevej 7 A, st. 12", 0), ("Prøvevej 7, kl.", -1), ("Prøvevej 7", None)],
)
def test_an_apartment_has_the_floor_of_its_address(kind, street, floor):
    [home] = parse_search(results(entry(1, type=kind, address=street))).homes
    assert (home.home_type, home.address.street, home.fields.floor) == (HomeType.APARTMENT, street, floor)


@pytest.mark.parametrize("kind", ["Andelsbolig", "Andelsbolig / Lejlighed", "Lejlighed / Andelsbolig"])
def test_a_cooperative_home_is_never_an_apartment(kind):
    [home] = parse_search(results(entry(1, type=kind))).homes
    assert home.home_type is HomeType.COOPERATIVE_HOME


@pytest.mark.parametrize(
    ("kind", "home_type", "is_for_all_year"),
    [
        ("Fritidsbolig", HomeType.HOLIDAY_HOME, None),
        ("Helårsgrund", HomeType.PLOT, True),
        ("Fritidsgrund", HomeType.PLOT, False),
    ],
)
def test_holiday_homes_and_plots_are_types_of_their_own(kind, home_type, is_for_all_year):
    [home] = parse_search(results(entry(1, type=kind))).homes
    assert (home.home_type, home.fields.is_for_all_year) == (home_type, is_for_all_year)


def test_the_page_of_a_cooperative_home_has_other_names_for_its_costs():
    rows = {"Købspris": "895.000 kr.", "Teknisk Pris": "1.295.000 kr.", "Ydelse": "4.100 kr. mdr."}
    fields = read(listing_page(economy=rows)).fields
    assert (fields.price, fields.technical_price, fields.owner_cost) == (895_000, 1_295_000, 4_100)


def test_a_home_for_rent_is_left_out():
    facts = [{"name": "MonthlyPayment", "value": "9.000 kr./md."}, {"name": "Rooms", "value": "2 rum"}]
    page = parse_search(results(entry(1, type="Lejlighed", price=0.0, factsDesktop=facts)))
    assert (page.homes, page.shown) == ([], 1)


def test_values_that_say_nothing_are_not_stated():
    facts = [{"name": "EnergyLabel", "value": "\0"}, {"name": "LivingAreaM2", "value": "0 m&sup2;"}]
    [home] = parse_search(results(entry(1, price=0.0, factsDesktop=facts))).homes
    assert (home.fields.price, home.fields.living_area, home.fields.energy_label) == (None, None, None)


def test_a_sold_home_is_sold():
    [home] = parse_search(results(entry(1, isSold=True))).homes
    assert home.status is Status.SOLD


def test_the_listing_page_gives_the_details():
    details = read(listing_page())
    fields = details.fields
    assert (fields.price, fields.owner_cost) == (Decimal(2195000), Decimal(2841))
    assert (fields.living_area, fields.plot_size) == (Decimal(129), Decimal(1402))
    assert fields.covered_parking == (garage(24), carport("18.5"))
    assert (fields.rooms, fields.bathrooms, fields.toilets, fields.floors) == (7, 2, 3, 2)
    assert (fields.build_year, fields.energy_label, fields.posted) == (1937, "D", date(2026, 12, 8))
    assert (fields.latitude, fields.longitude) == (56.15, 10.2)
    assert details.text == "Et dejligt hus.\n\nMed garage & have."


@pytest.mark.parametrize(
    ("facilities", "has_lift"), [(["Altan", "Elevator"], True), (["Altan"], None), ([], None)]
)
def test_the_page_of_an_apartment_gives_its_floor_and_names_a_lift(facilities, has_lift):
    facts = FACTS | {"Type": "Lejlighed", "Etage": "3.", "Ombygget": "1983"}
    details = read(listing_page(facts=facts, facilities=facilities))
    fields = details.fields
    # A lift that the page does not name is unknown, and not a "no".
    assert (fields.floor, fields.has_lift, fields.rebuilt_year) == (3, has_lift, 1983)
    assert details.problems == ()


def test_a_missing_row_is_not_stated():
    details = read(listing_page(facts={"Type": "Villa"}, economy={"Kontantpris": "1 kr."}))
    assert details.fields.owner_cost is None
    assert details.fields.covered_parking is None


def test_each_garage_has_a_row_of_its_own():
    row = "<tr><td>Garage</td>\n<td>24 m²</td></tr>"
    page = listing_page().replace(row, row + "<tr><td>Garage</td>\n<td>15 m²</td></tr>")
    assert read(page).fields.covered_parking == (garage(24), garage(15), carport("18.5"))


def test_a_page_without_economy_still_gives_the_other_details():
    fields = read(listing_page(economy=None)).fields
    assert (fields.price, fields.owner_cost) == (None, None)
    assert (fields.build_year, fields.plot_size) == (1937, Decimal(1402))


def test_the_prices_of_similar_homes_are_not_the_economy_of_this_home():
    similar = "<section><h2>Lignende villaer</h2><span>8.995.000 kr.</span></section>"
    page = listing_page(economy=None).replace("</html>", similar + "</html>")
    assert read(page).fields.build_year == 1937


@pytest.mark.parametrize(
    "economy",
    [
        "<table><tr><th>Pris</th></tr><tr><td>Pris nu</td><td>2.195.000 kr.</td></tr></table>",
        "<dl><dt>Udgift</dt><dd>kr. 2.841</dd></dl>",
    ],
)
def test_an_economy_under_other_names_is_a_changed_part(economy):
    page = listing_page(economy=None).replace("<table>", f"<section>{economy}<table>", 1)
    page = page.replace("</html>", "</section></html>")
    details = read(page)
    assert details.unreadable == {"price", "technical_price", "owner_cost"}
    assert details.fields.build_year == 1937


@pytest.mark.parametrize(
    ("old", "new", "part", "unreadable"),
    [
        ("Økonomi", "Pris", "Økonomi", "owner_cost"),
        ("Ejerudgift", "Udgift", "Ejerudgift", "owner_cost"),
        ("Boligfakta", "Fakta", "Boligfakta", "build_year"),
        ("Residence", "Place", "Residence", "latitude"),
        ("56.15", "nord", "Residence", "latitude"),
        ("2026-12-08T13:49:50", "i dag", "RealEstateListing", "posted"),
        ('"product"', '"thing"', "product", "text"),
    ],
)
def test_a_changed_part_costs_only_its_own_facts(old, new, part, unreadable):
    whole, details = read(listing_page()), read(listing_page().replace(old, new))
    [problem] = details.problems
    assert part in problem.part
    assert unreadable in problem.facts
    for name in ListingFields.model_fields:
        expected = None if name in problem.facts else getattr(whole.fields, name)
        assert getattr(details.fields, name) == expected
    assert details.text == (None if "text" in problem.facts else whole.text)


def test_a_part_that_the_page_leaves_out_is_not_a_problem():
    page = listing_page(facts={"Type": "Villa"}, economy=None, text="")
    assert read(page).problems == ()


def test_each_fact_of_a_part_is_a_listing_field():
    details = read(f'<link rel="canonical" href="{URL}"><p>Ejerudgift</p>')
    # The page never states the fee to an association, who owns the plot or what it is for.
    never = {"association_fee", "is_plot_shared", "is_for_all_year"}
    assert details.unreadable == {*ListingFields.model_fields, "text", "photos", "shop"} - never


@pytest.mark.parametrize(
    "page",
    [
        "<html><h1>Siden findes ikke</h1></html>",
        '<link rel="canonical" href="https://danbolig.dk/soeg/" />',
        listing_page(url=URL.replace("0550000001", "0550000002")),
    ],
)
def test_a_page_that_does_not_show_this_home_is_rejected(page):
    with pytest.raises(WrongPage):
        read(page)


@pytest.mark.parametrize(
    ("text", "missing"),
    [
        ("<html>", "JSON"),
        (json.dumps({"results": []}), "totalCount"),
        (json.dumps({"totalCount": 3}), "data"),
    ],
)
def test_a_changed_result_list_names_the_missing_part(text, missing):
    with pytest.raises(PageChanged, match=missing):
        parse_search(text)


@pytest.mark.parametrize(
    ("broken", "external_id", "reason"),
    [
        (entry(2, zipCode=None), "0550000002-055", '"zipCode" is missing'),
        (entry(2, price="ring"), "0550000002-055", "unexpected form"),
        (entry(2, factsDesktop=["7 rum"]), "0550000002-055", "unexpected form"),
        (entry(2, brokerId=None), None, '"brokerId" is missing'),
        ({"responseType": "property"}, None, '"data" is missing'),
        ({"responseType": "property", "data": []}, None, ""),
    ],
)
def test_a_home_that_cannot_be_read_costs_only_that_home(broken, external_id, reason):
    page = parse_search(results(entry(1), broken, entry(3)))
    first, skipped, last = page.homes
    assert (first.external_id, last.external_id) == ("0550000001-055", "0550000003-055")
    assert isinstance(skipped, UnreadableEntry)
    assert skipped.external_id == external_id
    assert reason in skipped.reason
    assert page.shown == 3


def test_the_search_passes_on_a_home_that_cannot_be_read():
    client = FakeClient(results(entry(1), entry(2, city=None)))
    _, skipped = Danbolig(client).search(AARHUS, ALL_TYPES)
    assert isinstance(skipped, UnreadableEntry)


def test_an_empty_result_is_not_an_error():
    assert parse_search(json.dumps({"totalCount": 0, "results": []})).homes == []


def test_the_search_reads_all_pages():
    client = FakeClient(results(entry(1), entry(2), total=3), results(foreign_entry(3), total=3))
    homes = list(Danbolig(client).search(AARHUS, ALL_TYPES))
    assert len(homes) == 3
    assert [body["page"] for body in client.asked] == [1, 2]
    assert client.asked[0]["filters"] == [{"key": "District", "value": "751"}]


def test_a_postcode_has_its_own_filter():
    client = FakeClient(results(entry(1)))
    list(Danbolig(client).search(Area(kind=AreaKind.POSTCODE, code="8000"), {HomeType.TERRACED_HOUSE}))
    assert client.asked[0]["filters"] == [{"key": "ZipcodeString", "value": "8000"}]


def test_a_list_that_ends_too_early_is_an_error():
    client = FakeClient(results(entry(1), total=50), results(total=50))
    with pytest.raises(SourceError, match="announced 50"):
        list(Danbolig(client).search(AARHUS, ALL_TYPES))


def test_a_home_that_another_index_shows_is_read_at_its_known_address():
    seller = ListingId(source="danbolig", external_id="0550000001-055")
    elsewhere = ListingRef(
        source="home",
        external_id="7",
        url="https://home.example/7",
        seller_listing=seller,
        address=Address(street="Prøvevej 1", postcode="8000", city="Aarhus C"),
        home_type=HomeType.HOUSE,
    )
    client = FakeClient(listing_page())
    assert Danbolig(client).read(elsewhere) is None
    assert Danbolig(client).read(elsewhere.model_copy(update={"seller_url": URL})) == read(listing_page())
    assert client.asked == [URL]


def test_another_agents_link_is_never_opened():
    [home] = parse_search(results(foreign_entry(1))).homes
    assert not isinstance(home, UnreadableEntry)
    client = FakeClient()
    with pytest.raises(ValueError, match="own homes"):
        Danbolig(client).read(home)
    assert client.asked == []


def test_a_page_without_a_photo_has_changed_where_it_keeps_them():
    """A listing always has photos. Floor plans alone mean that the gallery moved, as in December 2026."""
    details = read(listing_page(photos=GALLERY_PHOTOS))
    assert [one.is_floor_plan for one in details.photos] == [True]
    assert [(one.part, one.facts) for one in details.problems] == [("the photos", ("photos",))]
    assert read(listing_page(photos=GALLERY_PHOTOS, gallery=GALLERY)).problems == ()


def test_the_page_names_the_shop_that_handles_the_sale():
    assert read(listing_page()).shop == ListingShop(number=SHOP_NUMBER, link=SHOP_LINK, name=SHOP_NAME)


def test_a_broken_shop_part_costs_only_the_shop():
    details = read(listing_page(shop=employee_card(slug="")))
    assert details.shop is None
    assert details.unreadable == {"shop"}


def test_the_page_of_the_shop_states_its_name_and_address():
    agent = Danbolig(FakeClient(shop_page()))
    assert agent.read_shop(SHOP_LINK) == ShopFacts(name=SHOP_NAME, email="praeveby@danbolig.dk")
