import json
import os
from pathlib import Path

import httpx2
import pytest

from boligradar.model import Address
from boligradar.registers.addresses import AddressRegister
from boligradar.registers.base import Found, NotFound, Unavailable
from boligradar.registers.bifrost import Bifrost

KEY = "invented-key"
LIVE_KEY_FILE = "BOLIGRADAR_LIVE_ADDRESS_KEY_FILE"


def address(street="Prøvevej 4", postcode="8000"):
    return Address(street=street, postcode=postcode, city="Prøveby")


def match(street="Prøvevej", number="4", postcode="8000", point=(574743.25, 6223719.0), **parts):
    return {
        "components": {
            "street": street,
            "house_number": number,
            "postcodes": [{"postcode": postcode, "city": "Prøveby"}],
            "kommuner": [{"kommunekode": "0751", "kommune": "Aarhus"}],
            **parts,
        },
        "point": {"type": "Point", "coordinates": list(point)},
        "meta": {
            "score": 0.97,
            "upstream": {
                "entrance": {"source": "DAR.Husnummer", "id": "house-number"},
                "unit": {"source": "DAR.Adresse", "id": "dwelling"},
            },
        },
    }


class Service:
    """An invented address service. It gives the same matches for each address, or the replies in turn."""

    def __init__(self, *matches, replies=()):
        self.matches = list(matches)
        self.replies = list(replies)
        self.requests = []
        self.pauses = []

    def register(self, key=KEY):
        return AddressRegister(Bifrost(lambda: key, httpx2.MockTransport(self._reply), self.pauses.append))

    def _reply(self, request):
        self.requests.append(request)
        reply = self.replies.pop(0) if self.replies else None
        if isinstance(reply, Exception):
            raise reply
        entries = [{"input": None, "matches": self.matches} for _ in json.loads(request.content)]
        return reply or httpx2.Response(200, json=entries)

    def asked(self):
        return [json.loads(request.content) for request in self.requests]


def test_finds_the_house_number_with_its_municipality_and_position():
    service = Service(match())
    [answer] = service.register().lookup([address()])
    assert (answer.value.register_id, answer.value.municipality) == ("house-number", "751")
    # The city hall of Aarhus.
    assert (answer.value.latitude, answer.value.longitude) == pytest.approx((56.1525, 10.2032), abs=0.001)
    assert service.asked() == [
        [{"components": {"street": "Prøvevej", "house_number": "4", "postcode": "8000"}, "limit": 1}]
    ]


def test_positions_are_right_at_known_points():
    # The zone's central meridian is 9 degrees east by definition. The other is the city hall of Copenhagen.
    for point, expected in {
        (500000, 6206000): (55.999, 9.0),
        (724434.93, 6175755.61): (55.6757, 12.5697),
    }.items():
        [answer] = Service(match(point=point)).register().lookup([address()])
        assert (answer.value.latitude, answer.value.longitude) == pytest.approx(expected, abs=0.001)


def test_a_dwelling_has_the_id_of_the_dwelling():
    service = Service(match(floor="1", door="tv"))
    [answer] = service.register().lookup([address("Prøvevej 4, 1. tv")])
    assert (answer.value.register_id, answer.value.is_house_number) == ("dwelling", False)


def test_a_floor_without_its_door_still_gives_the_building():
    nearest = httpx2.Response(200, json=[{"matches": [match(floor="1", door="tv")]}])
    service = Service(match(), replies=[nearest])
    [answer] = service.register().lookup([address("Prøvevej 4, 1.")])
    assert (answer.value.register_id, answer.value.is_house_number) == ("house-number", True)
    assert "floor" not in service.asked()[1][0]["components"]


@pytest.mark.parametrize(
    "nearest",
    [
        match(number="5"),
        match(house_letter="A"),
        match(floor="1"),
        match(postcode="8200"),
        match(street="Prøveparkvej"),
        {**match(), "components": {"street": "Prøvevej", "postcodes": [{"postcode": "8000"}]}},
    ],
)
def test_a_neighbour_is_not_the_home(nearest):
    assert Service(nearest).register().lookup([address()]) == [NotFound()]


def test_an_address_that_the_register_does_not_have_is_not_found():
    assert Service().register().lookup([address()]) == [NotFound()]


def test_a_text_that_is_not_an_address_is_not_sent():
    service = Service(match())
    first, second = service.register().lookup([address("Prøvevej 12-14"), address()])
    assert isinstance(first, NotFound)
    assert isinstance(second, Found)
    assert len(service.asked()[0]) == 1


def test_many_addresses_go_in_requests_of_a_thousand():
    service = Service(match())
    streets = [f"{'x' * (1 + n // 900)}vej {n % 900 + 1}" for n in range(1001)]
    assert len(service.register().lookup([address(street) for street in streets])) == 1001
    assert [len(body) for body in service.asked()] == [1000, 1]


def test_the_key_is_in_the_header_only():
    service = Service(match())
    service.register().lookup([address()])
    [request] = service.requests
    assert request.headers["Authorization"] == f"Bearer {KEY}"
    assert KEY not in str(request.url)
    assert KEY not in request.content.decode()


def test_without_a_key_nothing_is_sent():
    service = Service(match())
    [answer] = service.register(key=None).lookup([address()])
    assert "no key" in answer.reason
    assert service.requests == []


@pytest.mark.parametrize(
    ("reply", "reason"),
    [
        (httpx2.Response(401, json={"detail": "invalid credential"}), "expired"),
        (httpx2.Response(500), "answered 500"),
        (httpx2.Response(200, text="<html>"), "cannot read"),
        (httpx2.Response(200, json=[]), "cannot read"),
        (httpx2.Response(200, json=[{"matches": [{"components": {}}]}, {}]), "cannot read"),
        (httpx2.Response(200, json=[{"matches": [], "error": "resolution failed"}]), "could not look up"),
        (httpx2.ConnectError(f"failed with {KEY}"), "did not answer"),
    ],
)
def test_a_fault_is_never_not_found_and_never_shows_the_key(reply, reason, caplog):
    [answer] = Service(replies=[reply]).register().lookup([address()])
    assert isinstance(answer, Unavailable)
    assert reason in answer.reason
    assert KEY not in answer.reason + caplog.text


def test_waits_for_a_busy_service_but_not_for_ever():
    busy = httpx2.Response(503, headers={"Retry-After": "2"})
    service = Service(match(), replies=[busy])
    assert isinstance(service.register().lookup([address()])[0], Found)
    assert service.pauses == [2]
    service = Service(match(), replies=[httpx2.Response(503, headers={"Retry-After": "900"})] * 3)
    assert isinstance(service.register().lookup([address()])[0], Unavailable)
    assert service.pauses == [10, 10]


@pytest.mark.skipif(LIVE_KEY_FILE not in os.environ, reason=f"set {LIVE_KEY_FILE} to call the real service")
def test_the_real_service_still_answers_as_expected():
    """Public buildings only."""
    key = Path(os.environ[LIVE_KEY_FILE]).expanduser().read_text().strip()
    hall, flat, missing = AddressRegister(Bifrost(lambda: key)).lookup(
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
