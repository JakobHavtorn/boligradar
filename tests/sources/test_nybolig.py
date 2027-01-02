from datetime import date
from decimal import Decimal

import pytest
from tests.sources.danbolig_pages import entry, results
from tests.sources.home_pages import sitemap
from tests.sources.nybolig_pages import (
    BROKER_ID,
    CASE,
    ECONOMY,
    HOME,
    LINK,
    MAP,
    SHOP_LINK,
    TEXT,
    linked,
    listing_page,
    shop_page,
)

from boligradar.model import Address, HomeType, ListingFields, ListingId, ListingShop, ShopFacts
from boligradar.sources.base import WrongPage
from boligradar.sources.danbolig import parse_search
from boligradar.sources.nybolig import Nybolig

ADDRESS = Address(street="Prøvevej 7A", postcode="8000", city="Aarhus C")
VILLAS = "/sitemaps/nybolig/cases-villa.xml"
TERRACED = "/sitemaps/nybolig/cases-terracedhouse.xml"
OTHERS = [
    f"/sitemaps/nybolig/cases-{name}.xml"
    for name in ("vacationhousing", "housingcooperative", "allyearroundplot", "vacationplot")
]
APARTMENTS = ["/sitemaps/nybolig/cases-condo.xml", "/sitemaps/nybolig/cases-villaapartment.xml"]


def read(page, address=ADDRESS):
    return Nybolig.parse_listing(page, LINK, CASE, address)


def renamed(rows, old, new):
    return {new if label == old else label: value for label, value in rows.items()}


class FakeClient:
    """Answers by path, and remembers what was asked."""

    def __init__(self):
        self.pages = {VILLAS: sitemap(LINK), TERRACED: sitemap(LINK + "9"), LINK: listing_page()}
        self.pages |= {path: sitemap(LINK + "9") for path in (*APARTMENTS, *OTHERS)}
        self.asked = []

    def get(self, path):
        self.asked.append(path)
        return self.pages[path]


def ref(case="12340000567891234nyb", kind="Villa"):
    """danbolig's entry for the home that has this case number there."""
    [home] = parse_search(
        results(entry(1, propertyId=case, address=ADDRESS.street, isDanbolig=False, type=kind))
    ).homes
    return home


def test_danbolig_names_the_case_of_nybolig():
    assert ref().seller_listing == ListingId(source="Nybolig", external_id=CASE)
    assert ref("567891234nyb").seller_listing is None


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
    assert (details.url, details.problems) == (LINK, ())
    assert details.text == "Hus med have\n\nEt dejligt hus.\nMed garage & have."


def test_the_page_does_not_say_whether_the_home_is_sold():
    assert read(listing_page()).is_sold is None


def test_a_garage_in_the_text_or_the_photos_is_not_a_fact():
    page = listing_page()
    assert "Garage" in page
    assert "Carport" in page
    assert read(page).fields.covered_parking is None


@pytest.mark.parametrize(("rooms", "expected"), [(8, 8), (0, None), (None, None)])
def test_the_data_gives_the_rooms_and_a_zero_is_unknown(rooms, expected):
    page = listing_page(HOME | {"Stue/V&#230;relser": "0/0"}, data=linked(numberOfRooms=rooms))
    details = read(page)
    assert (details.fields.rooms, details.problems) == (expected, ())


@pytest.mark.parametrize(
    ("stated", "built", "rebuilt"),
    [
        ("1905/1965", 1905, 1965),
        ("1950", 1950, None),
        ("1950/", 1950, None),
        ("1950/0000", 1950, None),
        ("/1965", None, 1965),
        ("0000/1965", None, 1965),
        ("", None, None),
    ],
)
def test_the_build_year_and_the_year_of_rebuilding_never_mix(stated, built, rebuilt):
    details = read(listing_page(HOME | {"Bygget/Ombygget": stated}))
    assert (details.fields.build_year, details.fields.rebuilt_year) == (built, rebuilt)
    assert details.problems == ()


@pytest.mark.parametrize("nothing", ["0", "-", ""])
def test_an_owner_cost_that_is_not_stated_is_unknown_and_never_zero(nothing):
    details = read(listing_page(economy=ECONOMY | {"Ejerudgift pr. md.": nothing}))
    assert (details.fields.owner_cost, details.problems) == (None, ())


def test_a_row_that_the_page_leaves_out_is_unknown():
    home = {label: value for label, value in HOME.items() if label not in ("Plan", "Grundst&#248;rrelse")}
    details = read(listing_page(home))
    assert (details.fields.floors, details.fields.plot_size, details.problems) == (None, None, ())


@pytest.mark.parametrize(
    ("page", "part", "unreadable"),
    [
        (
            listing_page(economy=renamed(ECONOMY, "Ejerudgift pr. md.", "Udgift pr. md.")),
            "Ejerudgift pr. md.",
            {"owner_cost"},
        ),
        (listing_page(renamed(HOME, "Boligareal", "Areal")), "Boligareal", {"living_area"}),
        (listing_page(HOME | {"Grundst&#248;rrelse": "stor"}), "plot size", {"plot_size"}),
        (
            listing_page(HOME | {"Bygget/Ombygget": "før krigen"}),
            "Bygget/Ombygget",
            {"build_year", "rebuilt_year"},
        ),
        (listing_page(economy={}), "Økonomien i boligen", {"price", "technical_price", "owner_cost"}),
        (listing_page(data=linked(numberOfRooms="mange")), "rooms", {"rooms"}),
        (listing_page(data=linked() | {"datePosted": "i går"}), "posted", {"posted"}),
        (listing_page(place=MAP.replace("map-thumb", "map")), "map", {"latitude", "longitude"}),
        (listing_page(text=TEXT.replace("wysiwyg", "body")), "text", {"text"}),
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


@pytest.mark.parametrize(
    "page",
    [
        "<html><h1>Siden findes ikke</h1></html>",
        listing_page(link=LINK + "9"),
        listing_page(link="https://www.nybolig.dk/"),
        listing_page(data={"@type": "WebPage"}),
        listing_page(data=linked(address=None)),
        listing_page(data=linked(address={"streetAddress": "Prøvevej 7B", "postalCode": "8000"})),
        listing_page(data=linked(address={"streetAddress": "Prøvevej 7A", "postalCode": "8200"})),
    ],
)
def test_a_page_that_does_not_show_this_home_is_rejected(page):
    with pytest.raises(WrongPage):
        read(page)


def test_the_page_of_an_apartment_gives_its_floor_and_needs_no_plot():
    rows = {label: value for label, value in HOME.items() if not label.startswith("Grundst")}
    page = listing_page(
        home=rows | {"Etage": "2. sal", "Altan": "Ja"},
        data=linked(**{"@type": "Apartment", "name": "Prøvevej 7A, 2. th., 8000 Aarhus C"}),
    )
    details = read(page, ADDRESS.model_copy(update={"street": "Prøvevej 7 A, 2. th"}))
    assert (details.fields.floor, details.fields.plot_size, details.problems) == (2, None, ())
    # The street in the data has no door, so only the name tells the neighbour apart.
    with pytest.raises(WrongPage):
        read(page, ADDRESS.model_copy(update={"street": "Prøvevej 7A, 2. tv"}))


@pytest.mark.parametrize("street", ["Prøvevej 7A", "Prøvevej 7 A, 2.", "Prøvevej 7A, 2. th"])
def test_an_index_can_leave_out_what_the_page_says_about_the_address(street):
    page = listing_page(data=linked(name="Prøvevej 7A, 2. th., 8000 Aarhus C"))
    assert read(page, ADDRESS.model_copy(update={"street": street})).fields.rooms == 7
    for other in ("Prøvevej 7", "Prøvevej 7A, 1.", "Prøvevej 7A, 20."):
        with pytest.raises(WrongPage):
            read(page, ADDRESS.model_copy(update={"street": other}))


def test_only_the_sitemap_of_the_home_type_is_read():
    client = FakeClient()
    agent = Nybolig(client)
    assert agent.read(ref()).fields.owner_cost == Decimal(2841)
    assert agent.read(ref("12340000999891234nyb")) is None
    assert client.asked == [VILLAS, LINK]
    assert agent.read(ref(kind="Rækkehus")) is None
    assert client.asked == [VILLAS, LINK, TERRACED]
    # Apartments in villas have a file of their own.
    assert agent.read(ref(kind="Lejlighed")) is None
    assert client.asked == [VILLAS, LINK, TERRACED, *APARTMENTS]


@pytest.mark.parametrize("home_type", HomeType)
def test_each_home_type_has_a_sitemap(home_type):
    home = ref("12340000999891234nyb").model_copy(update={"home_type": home_type})
    assert Nybolig(FakeClient()).read(home) is None


def test_the_page_of_a_cooperative_home_has_a_technical_price_and_a_fee():
    rows = {"Kontantpris": "895.000 kr.", "Boligydelse pr. md.": "3.503 kr.", "Teknisk pris": "1.276.240 kr."}
    fields = read(listing_page(economy=rows)).fields
    assert (fields.price, fields.technical_price, fields.owner_cost) == (895_000, 1_276_240, 3_503)


def test_a_home_of_another_agent_is_never_opened():
    home = ref().model_copy(update={"seller_listing": ListingId(source="home", external_id="1")})
    client = FakeClient()
    with pytest.raises(ValueError, match="its own homes"):
        Nybolig(client).read(home)
    assert client.asked == []


def test_the_page_names_the_shop_that_handles_the_sale():
    assert read(listing_page()).shop == ListingShop(number=BROKER_ID, link=SHOP_LINK, name="Nybolig Prøveby")


def test_a_page_without_the_shop_costs_only_the_shop():
    details = read(listing_page(broker=""))
    assert details.shop is None
    assert details.unreadable == {"shop"}


def test_the_page_of_the_shop_states_its_name_and_address():
    client = FakeClient()
    client.pages[SHOP_LINK] = shop_page()
    assert Nybolig(client).read_shop(SHOP_LINK) == ShopFacts(name="Nybolig Prøveby", email="8000@nybolig.dk")
