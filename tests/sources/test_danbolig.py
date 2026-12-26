import json
from datetime import date
from decimal import Decimal

import pytest
from tests.homes import carport, garage
from tests.sources.danbolig_pages import (
    PROMOTION,
    entry,
    foreign_entry,
    listing_page,
    results,
)

from boligradar.model import Area, AreaKind, HomeType, Status
from boligradar.sources.base import PageChanged, SourceError
from boligradar.sources.danbolig import Danbolig, parse_listing, parse_search

AARHUS = Area(kind=AreaKind.MUNICIPALITY, code="751")
ALL_TYPES = set(HomeType)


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
            entry(2, type="Lejlighed"),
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


def test_values_that_say_nothing_are_not_stated():
    facts = [{"name": "EnergyLabel", "value": "\0"}, {"name": "LivingAreaM2", "value": "0 m&sup2;"}]
    [home] = parse_search(results(entry(1, price=0.0, factsDesktop=facts))).homes
    assert (home.fields.price, home.fields.living_area, home.fields.energy_label) == (None, None, None)


def test_a_sold_home_is_sold():
    [home] = parse_search(results(entry(1, isSold=True))).homes
    assert home.status is Status.SOLD


def test_the_listing_page_gives_the_details():
    details = parse_listing(listing_page())
    fields = details.fields
    assert (fields.price, fields.owner_cost) == (Decimal(2195000), Decimal(2841))
    assert (fields.living_area, fields.plot_size) == (Decimal(129), Decimal(1402))
    assert fields.covered_parking == (garage(24), carport("18.5"))
    assert (fields.rooms, fields.bathrooms, fields.toilets, fields.floors) == (7, 2, 3, 2)
    assert (fields.build_year, fields.energy_label, fields.posted) == (1937, "D", date(2026, 12, 8))
    assert (fields.latitude, fields.longitude) == (56.15, 10.2)
    assert details.text == "Et dejligt hus.\n\nMed garage & have."


def test_a_missing_row_is_not_stated():
    details = parse_listing(listing_page(facts={"Type": "Villa"}, economy={"Kontantpris": "1 kr."}))
    assert details.fields.owner_cost is None
    assert details.fields.covered_parking is None


def test_each_garage_has_a_row_of_its_own():
    row = "<tr><td>Garage</td>\n<td>24 m²</td></tr>"
    page = listing_page().replace(row, row + "<tr><td>Garage</td>\n<td>15 m²</td></tr>")
    assert parse_listing(page).fields.covered_parking == (garage(24), garage(15), carport("18.5"))


def test_a_page_without_economy_still_gives_the_other_details():
    fields = parse_listing(listing_page(economy=None)).fields
    assert (fields.price, fields.owner_cost) == (None, None)
    assert (fields.build_year, fields.plot_size) == (1937, Decimal(1402))


def test_the_prices_of_similar_homes_are_not_the_economy_of_this_home():
    similar = "<section><h2>Lignende villaer</h2><span>8.995.000 kr.</span></section>"
    page = listing_page(economy=None).replace("</html>", similar + "</html>")
    assert parse_listing(page).fields.build_year == 1937


@pytest.mark.parametrize(
    "economy",
    [
        "<table><tr><th>Pris</th></tr><tr><td>Pris nu</td><td>2.195.000 kr.</td></tr></table>",
        "<dl><dt>Udgift</dt><dd>kr. 2.841</dd></dl>",
    ],
)
def test_an_economy_under_other_names_is_a_changed_page(economy):
    page = listing_page(economy=None).replace("<table>", f"<section>{economy}<table>", 1)
    page = page.replace("</html>", "</section></html>")
    with pytest.raises(PageChanged, match="Økonomi"):
        parse_listing(page)


@pytest.mark.parametrize(
    ("read", "missing"),
    [
        (lambda: parse_search("<html>"), "JSON"),
        (lambda: parse_search(json.dumps({"results": []})), "totalCount"),
        (lambda: parse_search(json.dumps({"totalCount": 3})), "data"),
        (lambda: parse_search(results(entry(1, zipCode=None))), "zipCode"),
        (lambda: parse_listing(listing_page().replace("Boligfakta", "Fakta")), "Boligfakta"),
        (lambda: parse_listing(listing_page().replace("Økonomi", "Pris")), "Økonomi"),
        (lambda: parse_listing(listing_page().replace("Ejerudgift", "Udgift")), "Ejerudgift"),
        (lambda: parse_listing(listing_page().replace("Residence", "Place")), "Residence"),
    ],
)
def test_a_changed_page_names_the_missing_part(read, missing):
    with pytest.raises(PageChanged) as error:
        read()
    assert missing in str(error.value)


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


def test_another_agents_link_is_never_opened():
    [home] = parse_search(results(foreign_entry(1))).homes
    client = FakeClient()
    with pytest.raises(ValueError, match="own listings"):
        Danbolig(client).fetch(home)
    assert client.asked == []
