import json
from decimal import Decimal

import pytest
from tests.app.fake_source import listing

from boligradar.model import (
    Address,
    CoveredParking,
    ListingFields,
    ListingId,
    ListingShop,
    ParkingKind,
    ShopFacts,
)
from boligradar.sources.base import PageMissing, WrongPage
from boligradar.sources.realmaeglerne import RealMaeglerne, parse_listing

CASE = "12345678"
MEDIA = "https://mediaserver.prod.realequity.dk/images"
ADDRESS = Address(street="Prøvevej 7", postcode="8000", city="Aarhus C")
LINK = "https://www.realmaeglerne.dk/bolig/12345678-proevevej-7"
FACTS = {
    "Sagsnummer": CASE,
    "Boligareal": "129 m²",
    "Garage/Carport": "19/16 m²",
    "Grundareal": "1.402 m²",
    "Bygget/ombygget": "1928 / 1935",
    "Etager": "2",
    "Antal rum": "7",
}


def rows(values):
    return "".join(
        f'<div class="table-item"><div>{name}</div> <div>{value}</div></div>'
        for name, value in values.items()
        if value is not None
    )


# The page names the shop that handles the sale: its own data states the number of the shop and its name,
# and the header links the page of the shop.
SHOP_NUMBER = "123"
SHOP_NAME = "RealMæglerne Prøveby"
SHOP = (
    '<div class="header__title"><span>RealMæglerne</span><span>'
    f'<a href="/{SHOP_NUMBER}/">Prøveby</a></span></div>'
    f'<span class="js-butikId d-none">R{SHOP_NUMBER}</span>'
    '<input type="hidden" class="js-choose-broker-name-val js-maegler-name-val" '
    f'value="{SHOP_NAME}">'
)


def shop_page(name=SHOP_NAME, email="123@mailreal.dk"):
    """The page of the shop, which holds the shop in its linked data."""
    shop = {"@type": "RealEstateAgent", "name": name, "email": email}
    data = json.dumps(shop)
    return f'<html><body><script type="application/ld+json">{data}</script></body></html>'


def page(
    street="Prøvevej 7, ", postcode="8000", owner_cost="Ejerudgift", text="<p>Et hus.</p>", shop=SHOP, **facts
):
    """An invented page, with the structure of 27 December 2026. `facts` replaces rows of the first table."""
    costs = {"Kontantpris": "2.195.000 kr.", owner_cost: "2.841 kr."}
    return f"""<html><script type="application/ld+json">{{"@type": "Residence", "address":
        {{"postalCode": "{postcode}", "streetAddress": "{street}"}}}}</script>{shop}
        <div class="table-wrapper js-table-wrapper">{rows(FACTS | facts)}
        <div class="table-item"><div>Energimærke</div><div data-energylabel="D"></div></div>
        </div><div class="table-wrapper">{rows(costs)}</div>
        <div class="image-gallery large-images"><img data-src="{MEDIA}/1/one.jpg/xl"></div>
        <div class="images-content"><div class="image-gallery large-images"></div>
        <div class="image-gallery"><img src="/none.png" data-src="{MEDIA}/1/one.jpg/lg"></div></div>
        <div class="blueprint-content"><img data-src="{MEDIA}/2/plan.jpg/xl"></div>
        <div class="text-wrapper"><div class="text-full">{text}</div></div></html>"""


def read(text, address=ADDRESS):
    return parse_listing(text, LINK, CASE, address)


def test_the_page_gives_the_details():
    details = read(page())
    assert details.fields == ListingFields(
        price=Decimal(2195000),
        owner_cost=Decimal(2841),
        living_area=Decimal(129),
        plot_size=Decimal(1402),
        rooms=7,
        floors=2,
        build_year=1928,
        rebuilt_year=1935,
        energy_label="D",
        covered_parking=(
            CoveredParking(kind=ParkingKind.GARAGE, area=Decimal(19)),
            CoveredParking(kind=ParkingKind.CARPORT, area=Decimal(16)),
        ),
    )
    assert (details.text, details.url, details.is_sold, details.problems) == ("Et hus.", LINK, None, ())


def test_a_row_that_is_not_there_is_unknown():
    details = read(page(Grundareal=None, Etager=None, **{"Garage/Carport": None}))
    assert (details.fields.plot_size, details.fields.floors, details.problems) == (None, None, ())
    assert details.fields.covered_parking is None


def test_an_area_that_we_cannot_divide_is_unknown():
    parking = read(page(**{"Garage/Carport": "35 m²"})).fields.covered_parking
    assert [one.area for one in parking] == [None, None]


def test_a_changed_part_costs_only_its_own_facts():
    details = read(page(owner_cost="Udgift", **{"Bygget/ombygget": "ukendt"}))
    assert details.unreadable == {"owner_cost", "build_year", "rebuilt_year"}
    assert (details.fields.price, details.fields.rooms) == (Decimal(2195000), 7)


def test_an_apartment_has_a_floor():
    at = ADDRESS.model_copy(update={"street": "Prøvevej 7, 2. tv."})
    assert read(page(street="Prøvevej 7, 2. tv"), at).fields.floor == 2


@pytest.mark.parametrize(
    "text",
    ["<html></html>", page(Sagsnummer="12345679"), page(street="Prøvevej 8, "), page(postcode="8200")],
)
def test_a_page_that_does_not_show_this_home_is_rejected(text):
    with pytest.raises(WrongPage):
        read(text)


class FakeClient:
    def __init__(self):
        self.asked = []

    def get(self, path):
        self.asked.append(path)
        if path != LINK:
            raise PageMissing("answered 404")
        return page()


def test_the_link_comes_from_the_case_number_and_the_address():
    client = FakeClient()
    reader = RealMaeglerne(client)
    home = listing(1).model_copy(
        update={"address": ADDRESS, "seller_listing": ListingId(source=reader.name, external_id=CASE)}
    )
    assert reader.read(home).fields.owner_cost == Decimal(2841)
    other = home.model_copy(update={"address": ADDRESS.model_copy(update={"street": "Prøvevej 9"})})
    assert reader.read(other) is None
    with pytest.raises(ValueError, match="its own homes"):
        reader.read(listing(1))
    assert len(client.asked) == 2


@pytest.mark.parametrize(
    ("stated", "case"), [("123-4567", "123-4567"), ("1234567", "123-4567"), ("123-4567", "1234567")]
)
def test_a_case_number_with_a_hyphen_names_the_same_case(stated, case):
    assert parse_listing(page(Sagsnummer=stated), LINK, case, ADDRESS).fields.owner_cost == Decimal(2841)


def test_the_link_keeps_the_hyphen_of_the_case_number():
    client = FakeClient()
    reader = RealMaeglerne(client)
    home = listing(1).model_copy(
        update={"address": ADDRESS, "seller_listing": ListingId(source=reader.name, external_id="123-4567")}
    )
    assert reader.read(home) is None
    assert client.asked == ["https://www.realmaeglerne.dk/bolig/123-4567-proevevej-7"]


def test_the_page_names_the_shop_that_handles_the_sale():
    assert read(page()).shop == ListingShop(number=f"R{SHOP_NUMBER}", link=f"/{SHOP_NUMBER}/", name=SHOP_NAME)


def test_a_page_without_the_shop_costs_only_the_shop():
    details = read(page(shop=""))
    assert details.shop is None
    assert details.unreadable == {"shop"}


def test_the_page_of_the_shop_states_its_name_and_address():
    class Client:
        def __init__(self):
            self.pages = {f"/{SHOP_NUMBER}/": shop_page()}
            self.asked = []

        def get(self, path):
            self.asked.append(path)
            return self.pages[path]

    agent = RealMaeglerne(Client())
    assert agent.read_shop(f"/{SHOP_NUMBER}/") == ShopFacts(name=SHOP_NAME, email="123@mailreal.dk")
