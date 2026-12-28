import json
from decimal import Decimal

import pytest
from tests.app.fake_source import listing
from tests.sources.home_pages import MISSING, replaced, sitemap

from boligradar.model import Address, CoveredParking, ListingFields, ListingId, ParkingKind
from boligradar.sources.base import WrongPage
from boligradar.sources.byens_bolig import ByensBolig, parse_listing

CASE = "00000000-1111-2222-3333-444444444444"
ADDRESS = Address(street="Prøvevej 7", postcode="2500", city="Valby")
LINK = f"https://www.byens-bolig.dk/ejendom/proevevej-7--2500-valby____{CASE}"


def image(name, kind, ai=None):
    return {
        "lgUrl": f"/media/images/1/{name}/lg",
        "description": "",
        "namespace": f"dk.example.image.{kind}",
        "aiMarking": ai,
    }


def page(**parts):
    """An invented page, with the structure of 27 December 2026. `parts` replaces values of the case."""
    case = {
        "id": CASE,
        "caseNumber": "123456789",
        "shortAddress": "Prøvevej 7, ",
        "zipAndCity": "2500 Valby",
        "isSold": False,
        "price": 2_195_000,
        "ownerExpensesTotalMonthly": 2841,
        "housingArea": 129,
        "plotArea": 402,
        "garageArea": 18,
        "carportArea": 0,
        "numberOfRooms": 7,
        "noOfStories": 2,
        "yearBuilt": 1937,
        "yearRenovationAddition": 0,
        "energyLabel": "D",
        "latitude": 55.66,
        "longitude": 12.5,
        "marketingTexts": {"headline": "Hus med have", "description": "$2a", "label": ""},
        "images": [
            image("Stue 1.jpg", "photo"),
            image("sofa.jpg", "photo", ai="staged"),
            image("plan.jpg", "drawing"),
        ],
    }
    text = "<p>Et hus.</p>"
    data = {"case": replaced(case, parts), "similar": [{"id": "other", "price": 1}]}
    pieces = f"2a:T{len(text.encode()):x},{text}6:{json.dumps(data, ensure_ascii=False)}\n"
    return f"<html><script>self.__next_f.push({json.dumps([1, pieces])})</script></html>"


def read(address=ADDRESS, **parts):
    return parse_listing(page(**parts), LINK, CASE, address)


def test_the_page_gives_the_details():
    details = read()
    assert details.fields == ListingFields(
        price=Decimal(2195000),
        owner_cost=Decimal(2841),
        living_area=Decimal(129),
        plot_size=Decimal(402),
        rooms=7,
        floors=2,
        build_year=1937,
        energy_label="D",
        latitude=55.66,
        longitude=12.5,
        covered_parking=(CoveredParking(kind=ParkingKind.GARAGE, area=Decimal(18)),),
    )
    assert (details.text, details.is_sold, details.problems) == ("Hus med have\n\nEt hus.", False, ())


def test_an_apartment_has_a_floor():
    at = ADDRESS.model_copy(update={"street": "Prøvevej 7, 4. tv."})
    assert read(at, shortAddress="Prøvevej 7, 4. tv").fields.floor == 4


@pytest.mark.parametrize(
    ("name", "unreadable"),
    [
        ("ownerExpensesTotalMonthly", {"owner_cost"}),
        ("carportArea", {"covered_parking"}),
        ("marketingTexts", {"text"}),
        ("isSold", set()),
    ],
)
def test_a_changed_part_costs_only_its_own_facts(name, unreadable):
    details = read(**{name: MISSING})
    assert (len(details.problems), details.unreadable) == (1, unreadable)
    assert (details.fields.price, details.is_sold) == (Decimal(2195000), None if name == "isSold" else False)


@pytest.mark.parametrize(
    "text",
    ["<html></html>", page(id="other"), page(shortAddress="Prøvevej 8, "), page(zipAndCity="2720 Vanløse")],
)
def test_a_page_that_does_not_show_this_home_is_rejected(text):
    with pytest.raises(WrongPage):
        parse_listing(text, LINK, CASE, ADDRESS)


class FakeClient:
    def __init__(self):
        self.pages = {"/sitemap.xml": sitemap(LINK, "https://www.byens-bolig.dk/om-os"), LINK: page()}
        self.asked = []

    def get(self, path):
        self.asked.append(path)
        return self.pages[path]


def test_its_homes_are_found_by_address():
    client = FakeClient()
    reader = ByensBolig(client)
    [case] = reader.cases_at(ADDRESS)
    home = listing(1).model_copy(
        update={"address": ADDRESS, "seller_listing": ListingId(source=reader.name, external_id=case)}
    )
    assert reader.read(home).fields.owner_cost == Decimal(2841)
    assert reader.cases_at(ADDRESS.model_copy(update={"postcode": "2720"})) == []
    with pytest.raises(ValueError, match="its own homes"):
        reader.read(listing(1))
    assert client.asked == ["/sitemap.xml", LINK]
