from datetime import date
from decimal import Decimal

import pytest
from tests.sources.danbolig_pages import entry, results
from tests.sources.home_pages import MISSING, sitemap
from tests.sources.lokalbolig_pages import (
    CASE,
    LINK,
    SHOP_LINK,
    case,
    listing_page,
    shop_page,
)

from boligradar.model import (
    Address,
    CoveredParking,
    HomeType,
    ListingFields,
    ListingId,
    ListingShop,
    ParkingKind,
    ShopFacts,
)
from boligradar.sources.base import WrongPage
from boligradar.sources.danbolig import parse_search
from boligradar.sources.lokalbolig import LokalBolig, parse_listing

ADDRESS = Address(street="Prøvevej 7A", postcode="8000", city="Aarhus C")
SITEMAP = "/bolig/sitemap.xml"


def read(page, address=ADDRESS):
    return parse_listing(page, LINK, CASE, address)


def read_case(at=ADDRESS, **parts):
    return read(listing_page(case(**parts)), at)


def parking(kind, area=None):
    return CoveredParking(kind=kind, area=None if area is None else Decimal(area))


class FakeClient:
    """Answers by path, and remembers what was asked."""

    def __init__(self):
        self.pages = {SITEMAP: sitemap(LINK, "https://www.lokalbolig.dk/bolig/"), LINK: listing_page()}
        self.asked = []

    def get(self, path):
        self.asked.append(path)
        return self.pages[path]


def ref(number="12-X000345618012lok"):
    """danbolig's entry for the home that has this case number there."""
    [home] = parse_search(
        results(entry(1, propertyId=number, address=ADDRESS.street, isDanbolig=False, type="Villa"))
    ).homes
    return home


def test_danbolig_names_the_case_of_lokalbolig():
    assert (ref().agent, ref().seller_listing) == (
        "LokalBolig",
        ListingId(source="LokalBolig", external_id=CASE),
    )


def test_another_case_number_with_the_same_ending_is_not_of_lokalbolig():
    other = ref("LL00001231234lok")
    assert (other.agent, other.seller_listing) == (None, None)


def test_the_page_gives_the_details():
    details = read(listing_page())
    assert details.fields == ListingFields(
        price=Decimal(2195000),
        owner_cost=Decimal(2841),
        living_area=Decimal(129),
        plot_size=Decimal(1402),
        rooms=7,
        bathrooms=2,
        toilets=3,
        floors=2,
        build_year=1937,
        energy_label="D",
        latitude=56.15,
        longitude=10.2,
        posted=date(2026, 12, 8),
        covered_parking=(parking(ParkingKind.GARAGE, 18),),
    )
    assert (details.url, details.is_sold, details.problems) == (LINK, False, ())
    assert details.text == (
        "Hus med have\n\nEt dejligt hus.\n1:Med æbletræer i haven.\n\nTaget er nyt.\n\n"
        "Stue\n\nMed garage & carport."
    )


def test_a_text_that_the_page_repeats_counts_once():
    assert read_case(teaser="Hus med have", body=None, sections=[]).text == "Hus med have"


def test_the_plot_of_an_association_is_not_the_plot_of_the_home():
    details = read_case(caseDataGeneral={"Boligtype": "Rækkehus (Ejerlejlighed)"})
    assert (details.fields.plot_size, details.fields.is_plot_shared, details.problems) == (None, True, ())
    # Without any plot, we do not know who owns one.
    assert read_case(caseDataGeneral={"Boligtype": "Villa"}, plotArea=0).fields.is_plot_shared is None


@pytest.mark.parametrize(
    ("written", "door", "street", "floor"), [("st", "th", "st. th", 0), ("2", None, "2.", 2)]
)
def test_an_apartment_has_a_floor_and_can_have_a_lift(written, door, street, floor):
    place = {"address__floor": written, "address__doorLocation": door}
    table = {"Boligtype": "Ejerlejlighed", "Elevator": "Ja"}
    address = ADDRESS.model_copy(update={"street": f"Prøvevej 7 A, {street}"})
    fields = read_case(address, caseDataGeneral=table, **place).fields
    assert (fields.floor, fields.has_lift) == (floor, True)
    del table["Elevator"]
    assert read_case(address, caseDataGeneral=table, **place).fields.has_lift is None


@pytest.mark.parametrize(
    ("buildings", "expected"),
    [
        ([], None),
        (None, None),
        ([{"title": "Udhus", "area": "8 m²"}], None),
        ([{"title": "Garage", "area": None}], (parking(ParkingKind.GARAGE),)),
        ([{"title": "Integreret carport", "area": "30 m²"}], (parking(ParkingKind.CARPORT, 30),)),
        ([{"title": "Garage/udhus", "area": "30 m²"}], (parking(ParkingKind.GARAGE),)),
        (
            [{"title": "Garage og carport", "area": "50 m²"}],
            (parking(ParkingKind.GARAGE), parking(ParkingKind.CARPORT)),
        ),
    ],
)
def test_a_garage_or_carport_counts_when_the_page_lists_it_as_a_building(buildings, expected):
    details = read_case(caseDataBuildings=buildings)
    assert (details.fields.covered_parking, details.problems) == (expected, ())


@pytest.mark.parametrize("nothing", [0, None, "$undefined"])
def test_an_empty_value_or_a_zero_is_unknown(nothing):
    details = read_case(monthlyOwnerCosts=nothing, roomCount=nothing, yearOfConstruction=nothing)
    fields = details.fields
    assert (fields.owner_cost, fields.rooms, fields.build_year, details.problems) == (None, None, None, ())


@pytest.mark.parametrize(
    ("state", "is_sold"), [("SOLD", True), ("UNDER_SALE", False), (None, False), ("RESERVED", None)]
)
def test_only_a_known_mark_says_whether_the_home_is_sold(state, is_sold):
    assert read_case(caseStatus__state=state).is_sold is is_sold


@pytest.mark.parametrize(
    ("path", "value", "part", "unreadable"),
    [
        ("monthlyOwnerCosts", MISSING, "monthlyOwnerCosts", {"owner_cost"}),
        ("cashPrice", "2.195.000 kr.", "price", {"price"}),
        ("caseDataGeneral", MISSING, "caseDataGeneral", {"plot_size", "is_plot_shared", "has_lift"}),
        ("coordinates", MISSING, "coordinates", {"latitude", "longitude"}),
        ("createdDate", "i går", "posted", {"posted"}),
        ("caseDataBuildings", ["Garage"], "covered parking", {"covered_parking"}),
        ("teaser", "$ff", "text", {"text"}),
        ("caseStatus", MISSING, "caseStatus", set()),
    ],
)
def test_a_changed_part_costs_only_its_own_facts(path, value, part, unreadable):
    whole, details = read(listing_page()), read_case(**{path: value})
    assert part in " ".join(problem.part for problem in details.problems)
    assert details.unreadable == unreadable
    for name in ListingFields.model_fields:
        expected = None if name in unreadable else getattr(whole.fields, name)
        assert getattr(details.fields, name) == expected
    assert details.text == (None if "text" in unreadable else whole.text)
    assert details.is_sold is (None if path == "caseStatus" else False)


@pytest.mark.parametrize(
    "page",
    [
        "<html><h1>Boligen kunne ikke findes</h1></html>",
        '<script>self.__next_f.push([1,"6:[1,"])</script>',
        listing_page(case(caseNumber="12-X0003457")),
        listing_page(case(caseNumber=MISSING)),
        listing_page(case(address=None)),
        listing_page(case(address__streetNumber="7B")),
        listing_page(case(address__zip=8200)),
    ],
)
def test_a_page_that_does_not_show_this_home_is_rejected(page):
    with pytest.raises(WrongPage):
        read(page)


def test_the_address_of_an_apartment_has_its_floor_and_door():
    page = listing_page(case(address__floor="st", address__doorLocation="th"))
    assert read(page, ADDRESS.model_copy(update={"street": "Prøvevej 7A, st. th."})).problems == ()
    with pytest.raises(WrongPage):
        read(page, ADDRESS.model_copy(update={"street": "Prøvevej 7A, 1. th."}))


def test_the_sitemap_is_read_once_and_gives_the_link():
    client = FakeClient()
    agent = LokalBolig(client)
    assert agent.read(ref()).fields.owner_cost == Decimal(2841)
    assert agent.read(ref("12-X000999918012lok")) is None
    assert agent.cases_at(ADDRESS) == [CASE]
    assert client.asked == [SITEMAP, LINK]


@pytest.mark.parametrize("home_type", HomeType)
def test_the_sitemap_has_every_home_type(home_type):
    home = ref().model_copy(update={"home_type": home_type})
    assert LokalBolig(FakeClient()).read(home).problems == ()


def test_a_home_of_another_agent_is_never_opened():
    home = ref().model_copy(update={"seller_listing": ListingId(source="home", external_id="1")})
    client = FakeClient()
    with pytest.raises(ValueError, match="its own homes"):
        LokalBolig(client).read(home)
    assert client.asked == []


def test_the_page_names_the_shop_that_handles_the_sale():
    assert read(listing_page()).shop == ListingShop(number="12", link=SHOP_LINK, name="LokalBolig Prøveby")


def test_a_page_without_the_shop_costs_only_the_shop():
    details = read(listing_page(shop=""))
    assert details.shop is None
    assert details.unreadable == {"shop"}


def test_the_page_of_the_shop_states_its_name_and_address():
    client = FakeClient()
    client.pages[SHOP_LINK] = shop_page()
    assert LokalBolig(client).read_shop(SHOP_LINK) == ShopFacts(
        name="LokalBolig Prøveby", email="praeveby@lokalbolig.dk"
    )
