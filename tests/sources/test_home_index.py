from decimal import Decimal

import pytest
from tests.sources.home_pages import (
    CASE,
    LINK,
    MISSING,
    foreign,
    listing_page,
    money,
    result,
    result_page,
    sitemap,
)

from boligradar.model import Area, HomeType, ListingFields, ListingId, ListingRef, UnreadableEntry
from boligradar.search.municipalities import MUNICIPALITIES
from boligradar.sources.base import AreaNotCovered, PageChanged, PageMissing, SourceError
from boligradar.sources.home import HomeAgent, parse_results
from boligradar.sources.home_places import MUNICIPALITY_PATHS

AARHUS, POSTCODE = Area.parse("municipality:751"), Area.parse("postcode:8000")
HOUSES, BOTH = {HomeType.HOUSE}, {HomeType.HOUSE, HomeType.TERRACED_HOUSE}
PLACE = "region-midtjylland/aarhus-kommune"
VILLAS, TERRACED = f"/til-salg/villa/{PLACE}/", f"/til-salg/raekkehus/{PLACE}/"
TOWN = f"/til-salg/villa/{PLACE}/aarhus-c/"
TOWNS = "/sitemaps/seo-landing-pages/1.xml"


class Site:
    """Answers by path, and with 404 for every other path."""

    def __init__(self, pages):
        self.pages = pages
        self.asked = []

    def get(self, path):
        self.asked.append(path)
        if path not in self.pages:
            raise PageMissing(f"{path} answered 404")
        return self.pages[path]


def search(site, area=AARHUS, home_types=HOUSES):
    return list(HomeAgent(site).search(area, home_types))


def town_site(**pages):
    return Site(
        {
            "/sitemaps/case.xml": sitemap(LINK),
            "/sitemaps/seo-landing-pages.xml": sitemap(f"https://home.dk{TOWNS}"),
            TOWNS: sitemap(f"https://home.dk{TOWN}", f"https://home.dk{TOWN}proevevej/"),
        }
        | pages
    )


def test_an_entry_gives_the_basic_fields():
    [home] = parse_results(result_page(result())).homes
    assert home.seller_listing == ListingId(source="home", external_id=CASE)
    assert (home.own, home.agent, home.url) == (True, "home", LINK)
    assert (home.address.street, home.address.postcode, home.address.city) == (
        "Prøvevej 7A",
        "8000",
        "Aarhus C",
    )
    assert home.fields == ListingFields(
        price=Decimal(2195000),
        living_area=Decimal(129),
        plot_size=Decimal(1402),
        latitude=56.15,
        longitude=10.2,
    )


def of(agent, number):
    return agent, ListingId(source=agent, external_id=number)


@pytest.mark.parametrize(
    ("case", "agent", "seller"),
    [
        ("12340000567891234nyb", "Nybolig", ListingId(source="Nybolig", external_id="n8912340000567")),
        ("12-X000345618012lok", "LokalBolig", ListingId(source="LokalBolig", external_id="12-X0003456")),
        ("LL00001231234lok", None, None),
        ("7891234_123456", "Nybolig", ListingId(source="Nybolig", external_id="7891234")),
        ("LL00001231977lok", *of("Lokalt Liebhaveri", "LL0000123")),
        ("LL4123(1977)", *of("Lokalt Liebhaveri", "LL4123")),
        ("LL4123(1978)", None, None),
        ("12345678(123)", *of("RealMæglerne", "12345678")),
        ("1234567(123)", *of("RealMæglerne", "1234567")),
        ("1234567(124)", None, None),
        ("123-4567(123)", *of("RealMæglerne", "123-4567")),
        ("123-45678(123)", *of("RealMæglerne", "123-45678")),
        ("123-4567(124)", None, None),
        ("123400005671234and", *of("&Living", "12340000567")),
        ("123400005671234lil", *of("Lilienhoff", "12340000567")),
        ("123400005671234bjo", *of("Bjørn & Byskov", "12340000567")),
        ("123400005671234gra", *of("Gravelstone", "12340000567")),
        ("123400005671234non", *of("Nonbo & Eland", "12340000567")),
        ("123400005671234xyz", None, None),
        ("12345678", "EDC", ListingId(source="EDC", external_id="12345678")),
    ],
)
def test_the_case_number_of_another_agent_names_its_own_listing(case, agent, seller):
    [home] = parse_results(result_page(foreign(case, "Prøvevej 9"))).homes
    assert (home.own, home.agent, home.seller_listing) == (False, agent, seller)
    assert home.url.startswith("https://www.boligsiden.example/")


@pytest.mark.parametrize(
    ("written", "street"),
    [
        ("Prøvevej 7, Landsby", "Prøvevej 7"),
        ("Prøvevej 7, 1. th.", "Prøvevej 7, 1. th."),
        ("Prøvevej 7, st., Landsby", "Prøvevej 7, st."),
    ],
)
def test_the_village_is_left_out_of_the_address_and_the_floor_is_not(written, street):
    [home] = parse_results(result_page(result(street=written))).homes
    assert home.address.street == street


@pytest.mark.parametrize(
    ("kind", "home_type", "is_for_all_year"),
    [
        ("AllotmentHut", HomeType.HOLIDAY_HOME, None),
        ("HousingCooperative", HomeType.COOPERATIVE_HOME, None),
        ("AllYearRoundPlot", HomeType.PLOT, True),
        ("AllotmentPlot", HomeType.PLOT, False),
    ],
)
def test_each_name_of_a_type(kind, home_type, is_for_all_year):
    is_plot = home_type is HomeType.PLOT
    [home] = parse_results(result_page(result(type=kind, isPlot=is_plot))).homes
    assert (home.home_type, home.fields.is_for_all_year) == (home_type, is_for_all_year)


def test_the_address_of_a_plot_keeps_the_words_that_tell_it_from_others():
    [home] = parse_results(result_page(result(street="Prøvevej, Grund 4", type="AllYearRoundPlot"))).homes
    assert home.address.street == "Prøvevej, Grund 4"


def test_a_price_of_zero_is_unknown():
    [home] = parse_results(result_page(result(offer__price=money(0), stats__plotArea=0))).homes
    assert (home.fields.price, home.fields.plot_size) == (None, None)


@pytest.mark.parametrize(
    "parts",
    [
        {"type": "Vacation"},
        {"isRentalCase": True},
        {"isPlot": True},
        {"isComingSoon": True},
    ],
)
def test_homes_that_we_do_not_use_are_left_out_but_count_as_shown(parts):
    page = parse_results(result_page(result(**parts)))
    assert (page.homes, page.shown) == ([], [CASE])


@pytest.mark.parametrize("parts", [{"address__full": "Prøvevej 7"}, {"url": None}, {"offer": MISSING}])
def test_an_entry_that_looks_changed_is_reported_with_its_id(parts):
    [entry] = parse_results(result_page(result(**parts))).homes
    assert isinstance(entry, UnreadableEntry)
    assert entry.external_id == CASE


@pytest.mark.parametrize("page", ["<html></html>", "<html><script id='__NUXT_DATA__'>[]</script></html>"])
def test_another_page_is_never_an_empty_result(page):
    with pytest.raises(PageChanged):
        parse_results(page)


def test_each_municipality_has_a_link():
    assert MUNICIPALITY_PATHS.keys() == MUNICIPALITIES.keys()
    assert len(set(MUNICIPALITY_PATHS.values())) == len(MUNICIPALITIES)


def test_a_municipality_is_read_page_by_page_for_each_type():
    site = Site(
        {
            VILLAS: result_page(result("1"), result("2"), total=3, has_next=True),
            # The order can change while we read, so a home can come twice.
            f"{VILLAS}?page=2": result_page(result("2"), result("3"), total=3),
            TERRACED: result_page(result("4", type="TerracedHouse")),
        }
    )
    homes = search(site, home_types=BOTH)
    assert [(home.external_id, home.home_type) for home in homes] == [
        ("1", HomeType.HOUSE),
        ("2", HomeType.HOUSE),
        ("3", HomeType.HOUSE),
        ("4", HomeType.TERRACED_HOUSE),
    ]
    assert len(site.asked) == 3


def test_apartments_in_blocks_and_in_villas_have_pages_of_their_own():
    blocks, villas = (f"/til-salg/{kind}/{PLACE}/" for kind in ("lejlighed", "villalejlighed"))
    site = Site(
        {
            blocks: result_page(result("1", "Prøvevej 7, 2. tv.", type="Condo")),
            villas: result_page(result("2", "Prøvevej 9, st.", type="VillaApartment")),
        }
    )
    homes = search(site, home_types={HomeType.APARTMENT})
    assert [(home.home_type, home.address.street, home.fields.floor) for home in homes] == [
        (HomeType.APARTMENT, "Prøvevej 7, 2. tv.", 2),
        (HomeType.APARTMENT, "Prøvevej 9, st.", 0),
    ]
    assert site.asked == [blocks, villas]


def test_a_municipality_can_have_no_apartments():
    countrywide = {f"/til-salg/{kind}/": result_page() for kind in ("lejlighed", "villalejlighed")}
    assert search(Site(countrywide | {VILLAS: result_page(result())}), home_types={HomeType.APARTMENT}) == []
    # Without its page of houses, the link of the municipality has changed.
    with pytest.raises(PageChanged):
        search(Site(countrywide), home_types={HomeType.APARTMENT})


def test_a_result_with_far_fewer_homes_than_announced_fails():
    with pytest.raises(SourceError, match="announced 40 homes"):
        search(Site({VILLAS: result_page(result(), total=40)}))


def test_an_announced_page_that_is_missing_fails():
    with pytest.raises(SourceError, match="no page 2"):
        search(Site({VILLAS: result_page(result(), total=2, has_next=True)}))


def test_a_type_without_homes_has_no_page():
    site = Site({VILLAS: result_page(result()), "/til-salg/raekkehus/": result_page()})
    assert len(search(site, home_types=BOTH)) == 1


def test_a_link_that_has_changed_is_never_no_homes():
    with pytest.raises(PageChanged):
        search(Site({VILLAS: result_page(result())}), home_types=BOTH)
    with pytest.raises(PageChanged):
        search(Site({"/til-salg/villa/": result_page()}))


def test_a_postcode_is_read_through_the_pages_of_its_town():
    site = town_site(**{TOWN: result_page(result("1"), result("2", postcode="8001"))})
    index = HomeAgent(site)
    for _ in range(2):
        assert [home.external_id for home in index.search(POSTCODE, HOUSES)] == ["1"]
    # The links of the towns are read once per round.
    assert site.asked.count(TOWNS) == 1


def test_streets_in_the_middle_of_copenhagen_share_the_page_of_their_town():
    place = "region-hovedstaden/koebenhavn-kommune/koebenhavn-k"
    page, category = f"/til-salg/villa/{place}/", "/til-salg/raekkehus/"
    case = "https://home.dk/salg/huse-villaer/proevevej-1-1050-koebenhavn-k/sag-1230004567/"
    site = town_site(
        **{
            "/sitemaps/case.xml": sitemap(case),
            TOWNS: sitemap(f"https://home.dk{page}"),
            page: result_page(result("1", postcode="1061"), result("2", postcode="1499")),
            category: result_page(),
        }
    )
    index = HomeAgent(site)
    found = {
        code: [home.external_id for home in index.search(Area.parse(f"postcode:{code}"), BOTH)]
        for code in ("1061", "1062", "1499")
    }
    assert found == {"1061": ["1"], "1062": [], "1499": ["2"]}
    # Also a missing page is asked for once.
    assert (site.asked.count(page), site.asked.count(f"{category}{place}/")) == (1, 1)
    with pytest.raises(AreaNotCovered):
        list(index.search(Area.parse("postcode:1500"), BOTH))


def test_a_town_without_homes_is_empty():
    assert search(town_site(**{"/til-salg/villa/": result_page()}), POSTCODE) == []


def test_a_postcode_that_we_cannot_ask_for_is_not_an_empty_one():
    with pytest.raises(AreaNotCovered, match="no page for this postcode"):
        search(town_site(), Area.parse("postcode:5970"))


def test_an_own_home_from_the_result_is_read_without_the_sitemap():
    site = Site({VILLAS: result_page(result()), LINK: listing_page()})
    index = HomeAgent(site)
    [home] = index.search(AARHUS, HOUSES)
    assert isinstance(home, ListingRef)
    assert index.read(home).fields.owner_cost == Decimal(2841)
    assert site.asked == [VILLAS, LINK]
