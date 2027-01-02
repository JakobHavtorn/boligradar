import pytest
from fastapi.testclient import TestClient

from boligradar.app.collecting.collector import Collector
from boligradar.app.collecting.source_list import Sources
from boligradar.app.demo.demo import InventedKey, InventedPostcodes, InventedRoads
from boligradar.app.demo.demo_model import InventedSignIns
from boligradar.app.storage.map_store import MapStore
from boligradar.app.storage.settings import Settings
from boligradar.app.web.api import Services, create_api
from boligradar.model import RegisteredAddress
from boligradar.registers.base import Found, NotFound, Unavailable

KNOWN = RegisteredAddress(
    register_id="1", municipality="751", latitude=56.15, longitude=10.2, is_house_number=True
)


@pytest.fixture
def find(database, tmp_path):
    def ask(answer, street="Prøvevej 1", postcode="8000"):
        class Register:
            name = credit = "Test"

            def lookup(self, questions):
                return [answer for _ in questions]

        api = create_api(
            database,
            Settings(),
            Collector(database, Sources({})),
            MapStore(tmp_path / "map"),
            InventedRoads(),
            Services(Register(), InventedPostcodes(), {"datafordeler": InventedKey()}),
            InventedSignIns(),
            tmp_path / "no-page",
        )
        client = TestClient(api, base_url="http://localhost:8765")
        return client.post("/api/places/find", json={"street": street, "postcode": postcode})

    return ask


def test_an_address_gets_its_position(find):
    assert find(Found(KNOWN)).json() == {"point": [10.2, 56.15]}


@pytest.mark.parametrize(
    ("answer", "status", "key", "values"),
    [
        (NotFound(), 404, "error.address_unknown", []),
        (
            Unavailable("Datafordeler does not answer."),
            503,
            "error.place_unavailable",
            ["Datafordeler does not answer."],
        ),
        (Unavailable("There is no key."), 503, "error.place_unavailable", ["There is no key."]),
    ],
)
def test_each_way_to_fail_has_its_own_reason(find, answer, status, key, values):
    reply = find(answer)
    assert reply.status_code == status
    assert reply.json()["detail"] == {"key": key, "values": values}


def test_a_postcode_has_four_digits(find):
    assert find(Found(KNOWN), postcode="80").status_code == 422
