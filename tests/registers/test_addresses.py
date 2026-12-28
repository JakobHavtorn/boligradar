import httpx2
import pytest
from tests.registers.fake_datafordeler import FakeDatafordeler, live_service, needs_live_key

from boligradar.model import Address
from boligradar.registers.addresses import AddressRegister
from boligradar.registers.base import NotFound, Unavailable


def address(street="Prøvevej 4", postcode="8000"):
    return Address(street=street, postcode=postcode, city="Prøveby")


def house(key, number, road="road", postcode="p8000", status="3"):
    return {
        "id_lokalId": key,
        "navngivenVej": road,
        "postnummer": postcode,
        "husnummertekst": number,
        "status": status,
        "adgangspunkt": "point",
        "kommuneinddeling": "m",
    }


def dwelling(key, floor, door, status="3"):
    return {
        "id_lokalId": key,
        "husnummer": "four",
        "etagebetegnelse": floor,
        "doerbetegnelse": door,
        "status": status,
    }


def fake(**changes):
    """A road with a few numbers. It is in two postcodes, and another one has a similar name."""
    tables = {
        "DAR_Postnummer": [
            {"id_lokalId": "p8000", "postnr": "8000"},
            {"id_lokalId": "p8200", "postnr": "8200"},
        ],
        "DAR_NavngivenVejPostnummer": [
            {"navngivenVej": "road", "postnummer": "p8000"},
            {"navngivenVej": "road", "postnummer": "p8200"},
            {"navngivenVej": "other", "postnummer": "p8000"},
        ],
        "DAR_NavngivenVej": [
            {"id_lokalId": "road", "vejnavn": "Søndre Prøvevej"},
            {"id_lokalId": "other", "vejnavn": "Prøveparkvej"},
        ],
        "DAR_Husnummer": [
            house("four", "4"),
            house("four-a", "4A"),
            house("four-in-8200", "4", postcode="p8200"),
            house("old", "6", status="4"),
            house("early", "8", status="2"),
            house("twice", "10"),
            house("twice-early", "10", status="2"),
        ],
        "DAR_Adresse": [
            dwelling("whole", None, None),
            dwelling("first-left", "1", "tv"),
            dwelling("ground", "st", None),
            dwelling("gone", "2", "tv", status="4"),
        ],
        "DAR_Adressepunkt": [{"id_lokalId": "point", "position": {"wkt": "POINT (574743.25 6223719.0)"}}],
        "DAGI_Kommuneinddeling": [{"id_lokalId": "m", "kommunekode": "0751"}],
        **changes,
    }
    return FakeDatafordeler(tables)


def ask(*questions, service=None):
    return AddressRegister((service or fake()).service).lookup(questions)


def test_finds_the_house_number_with_its_municipality_and_position():
    [answer] = ask(address("Sdr. Prøvevej 4"))
    assert (answer.value.register_id, answer.value.municipality) == ("four", "751")
    assert answer.value.is_house_number
    # The city hall of Aarhus.
    assert (answer.value.latitude, answer.value.longitude) == pytest.approx((56.1525, 10.2032), abs=0.001)


@pytest.mark.parametrize(
    ("street", "postcode", "expected"),
    [
        ("søndre prøvevej 4a", "8000", "four-a"),
        ("Søndre Prøvevej 4", "8200", "four-in-8200"),
        ("Søndre Prøvevej 8", "8000", "early"),
        # The address in use wins from the preliminary one.
        ("Søndre Prøvevej 10", "8000", "twice"),
    ],
)
def test_every_part_of_the_address_counts(street, postcode, expected):
    [answer] = ask(address(street, postcode))
    assert answer.value.register_id == expected


@pytest.mark.parametrize(
    "asked",
    [
        address("Søndre Prøvevej 5"),
        address("Søndre Prøvevej 4B"),
        address("Søndre Prøvevej 6"),
        address("Prøvevej 4"),
        address("Søndre Prøvevej 8", "8200"),
        address("Søndre Prøvevej 4", "9999"),
    ],
)
def test_a_neighbour_is_not_the_home(asked):
    assert ask(asked) == [NotFound()]


def test_two_roads_with_one_name_give_no_answer():
    roads = [{"id_lokalId": one, "vejnavn": "Prøvevej"} for one in ("road", "other")]
    houses = [house("one", "4"), house("two", "4", road="other")]
    service = fake(DAR_NavngivenVej=roads, DAR_Husnummer=houses)
    assert ask(address("Prøvevej 4"), service=service) == [NotFound()]


@pytest.mark.parametrize(
    ("written", "expected", "is_house_number"),
    [
        ("Søndre Prøvevej 4, 1. tv", "first-left", False),
        ("Søndre Prøvevej 4, st.", "ground", False),
        # Without its door, the floor still gives the building. So does a dwelling that is no longer there.
        ("Søndre Prøvevej 4, 1.", "four", True),
        ("Søndre Prøvevej 4, 2. tv", "four", True),
    ],
)
def test_a_dwelling_has_the_id_of_the_dwelling(written, expected, is_house_number):
    [answer] = ask(address(written))
    assert (answer.value.register_id, answer.value.is_house_number) == (expected, is_house_number)


def test_a_text_that_is_not_an_address_is_not_sent():
    service = fake()
    first, second = ask(address("Prøvevej 12-14"), address("Søndre Prøvevej 4"), service=service)
    assert isinstance(first, NotFound)
    assert second.value.register_id == "four"
    service = fake()
    assert ask(address("Prøvevej 12-14"), service=service) == [NotFound()]
    assert service.requests == []


def test_many_homes_need_few_requests():
    service = fake()
    ask(*(address(f"Søndre Prøvevej {number}") for number in range(1, 400)), service=service)
    assert len(service.requests) == 6


def test_a_fault_at_any_step_is_never_not_found():
    steps = len(_requests_of_one_lookup())
    for step in range(steps):
        service = fake()
        service.replies = [*_requests_of_one_lookup()[:step], httpx2.Response(500)]
        asked = [address("Prøvevej 12-14"), address("Søndre Prøvevej 4, 1. tv")]
        no_address, home = ask(*asked, service=service)
        assert no_address == NotFound()
        assert isinstance(home, Unavailable)


def _requests_of_one_lookup():
    """The replies of the invented service to one lookup, in order."""
    service = fake()
    ask(address("Søndre Prøvevej 4, 1. tv"), service=service)
    return service.sent


@needs_live_key
def test_the_real_service_still_answers_as_expected():
    """Public buildings only."""
    hall, flat, missing = AddressRegister(live_service()).lookup(
        [
            Address(street="Rådhuspladsen 1", postcode="1550", city="København V"),
            Address(street="Åboulevarden 37, 1.", postcode="8000", city="Aarhus C"),
            Address(street="Rådhuspladsen 999", postcode="8000", city="Aarhus C"),
        ]
    )
    assert hall.value.register_id == "0a3f507a-ec01-32b8-e044-0003ba298018"
    assert (hall.value.latitude, hall.value.longitude) == pytest.approx((55.6757, 12.5697), abs=0.001)
    assert flat.value.municipality == "751"
    assert missing == NotFound()
