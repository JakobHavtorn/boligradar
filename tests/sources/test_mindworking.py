from datetime import date
from decimal import Decimal

import pytest
from tests.sources.danbolig_pages import entry, results
from tests.sources.home_pages import MISSING, sitemap
from tests.sources.mindworking_pages import CASE, link, listing_page

from boligradar.model import (
    Address,
    CoveredParking,
    ListingFields,
    ListingId,
    ListingShop,
    ParkingKind,
)
from boligradar.sources.all_sources import READERS
from boligradar.sources.base import WrongPage
from boligradar.sources.danbolig import parse_search
from boligradar.sources.mindworking import Gravelstone, LokaltLiebhaveri, MindworkingAgent, parse_listing

ADDRESS = Address(street="Prøvevej 7A", postcode="8000", city="Aarhus C")
AGENTS = [one for one in READERS.values() if issubclass(one, MindworkingAgent)]
URL = link("https://agent.example")


def read(at=ADDRESS, /, **parts):
    return parse_listing(listing_page(**parts), URL, CASE, at)


def sold_by(agent, case=CASE):
    [home] = parse_search(results(entry(1, propertyId="1", address=ADDRESS.street, type="Villa"))).homes
    return home.model_copy(update={"seller_listing": ListingId(source=agent, external_id=case)})


class FakeClient:
    """Answers by path, and remembers what was asked."""

    def __init__(self, site):
        self.pages = {
            "/sitemap.xml": sitemap(link(site), f"{site}/", f"{site}/om-os/"),
            link(site): listing_page(),
        }
        self.asked = []

    def get(self, path):
        self.asked.append(path)
        return self.pages[path]


def test_the_page_gives_the_details():
    details = read()
    assert details.fields == ListingFields(
        price=Decimal(2195000),
        owner_cost=Decimal("2841.52"),
        living_area=Decimal(129),
        plot_size=Decimal(1402),
        rooms=7,
        bathrooms=2,
        toilets=3,
        floors=2,
        build_year=1937,
        rebuilt_year=1998,
        energy_label="A2015",
        latitude=56.15,
        longitude=10.2,
        posted=date(2026, 12, 8),
        covered_parking=(CoveredParking(kind=ParkingKind.GARAGE, area=Decimal(18)),),
    )
    assert (details.url, details.is_sold, details.problems) == (URL, False, ())
    assert details.text == "Hus med have\n\nTaget er nyt."


def test_a_zero_or_an_empty_value_is_unknown():
    details = read(roomsBath=0, yearRebuilt=0, areaGarage=0, energyMark="", ownerSpendingPerMonth=None)
    fields = details.fields
    assert (fields.bathrooms, fields.rebuilt_year, fields.covered_parking) == (None, None, None)
    assert (fields.energy_label, fields.owner_cost, details.problems) == (None, None, ())


@pytest.mark.parametrize(("value", "has_lift"), [("Ja", True), (0, None), (False, None), ("", None)])
def test_only_a_yes_tells_about_the_lift(value, has_lift):
    details = read(hasElevator=value)
    assert (details.fields.has_lift, details.problems) == (has_lift, ())


def test_the_address_of_an_apartment_has_its_floor():
    at = ADDRESS.model_copy(update={"street": "Prøvevej 7 A, st. tv"})
    assert read(at, address="Prøvevej 7A, st. tv.").fields.floor == 0
    with pytest.raises(WrongPage):
        read(at, address="Prøvevej 7A, 1. tv.")


def test_a_sold_home_is_sold():
    assert read(isSold=True).is_sold is True


@pytest.mark.parametrize(
    ("name", "value", "unreadable"),
    [
        ("ownerSpendingPerMonth", MISSING, {"owner_cost"}),
        ("priceSale", "2.195.000 kr.", {"price"}),
        ("areaGarage", MISSING, {"covered_parking"}),
        ("hasElevator", "Måske", {"has_lift"}),
        ("firstListingDate", "i går", {"posted"}),
        ("descriptionHtml", MISSING, {"text"}),
        ("isSold", MISSING, set()),
    ],
)
def test_a_changed_part_costs_only_its_own_facts(name, value, unreadable):
    whole, details = read(), read(**{name: value})
    assert (len(details.problems), details.unreadable) == (1, unreadable)
    for field in ListingFields.model_fields:
        assert getattr(details.fields, field) == (
            None if field in unreadable else getattr(whole.fields, field)
        )
    assert details.is_sold is (None if name == "isSold" else False)


@pytest.mark.parametrize(
    "page",
    [
        "<html><h1>Siden findes ikke</h1></html>",
        "<script>var caseData={</script>",
        listing_page(caseNumber="12340000568"),
        listing_page(caseNumber=MISSING),
        listing_page(address="Prøvevej 7B"),
        listing_page(zipCode=8200),
    ],
)
def test_a_page_that_does_not_show_this_home_is_rejected(page):
    with pytest.raises(WrongPage):
        parse_listing(page, URL, CASE, ADDRESS)


@pytest.mark.parametrize("agent", AGENTS, ids=lambda agent: agent.name)
def test_each_agent_reads_its_own_homes_on_its_own_site(agent):
    client = FakeClient(agent.site)
    reader = agent(client)
    assert reader.read(sold_by(agent.name)).fields.owner_cost == Decimal("2841.52")
    assert reader.read(sold_by(agent.name, "12340009999")) is None
    with pytest.raises(ValueError, match="its own homes"):
        reader.read(sold_by("home"))
    assert reader.cases_at(ADDRESS) == [CASE]
    assert client.asked == ["/sitemap.xml", link(agent.site)]


def test_the_page_names_the_department_that_handles_the_sale():
    assert read().shop == ListingShop(number="1234")


def test_a_changed_department_costs_only_the_shop():
    details = read(departmentId=MISSING)
    assert details.shop is None
    assert details.unreadable == {"shop"}


def test_an_agent_with_a_single_office_is_its_own_shop():
    """Its pages name no shop, so the general address of the agent counts as the shop's."""
    for agent in (LokaltLiebhaveri, Gravelstone):
        assert agent.is_single_office
        details = parse_listing(listing_page(), URL, CASE, ADDRESS, agent)
        assert (details.shop, details.unreadable) == (None, frozenset())
