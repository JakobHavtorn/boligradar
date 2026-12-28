from fastapi.testclient import TestClient
from tests.app.fake_source import AREA, listing

from boligradar.app.api import Services, create_api
from boligradar.app.collector import Collector
from boligradar.app.demo import InventedBorders, InventedPostcodes, InventedRegister, InventedRoads
from boligradar.app.demo_model import InventedModel
from boligradar.app.home_store import HomeStore, now
from boligradar.app.look_up import Registers
from boligradar.app.map_store import MapStore
from boligradar.app.settings import Settings
from boligradar.app.source_list import Sources
from boligradar.registers.datafordeler import KeyState


class Key:
    state = KeyState.REFUSED

    def key_state(self, *, try_now=False):
        return KeyState.WORKS if try_now else self.state


def test_a_key_that_works_again_looks_up_what_had_to_wait(database, tmp_path):
    collector = Collector(database, Sources({}), registers=Registers(InventedRegister(), InventedBorders()))
    maps = MapStore(tmp_path / "map")
    api = create_api(
        database,
        Settings(),
        collector,
        maps,
        InventedRoads(),
        Services(InventedRegister(), InventedPostcodes(), Key()),
        InventedModel(),
        tmp_path / "no-page",
    )
    client = TestClient(api, base_url="http://localhost:8765")
    HomeStore(database).save_ref(listing(1), AREA, now())
    first = client.get("/api/register-key").json()
    assert first["state"] == "refused"
    assert first["account_url"].startswith("https://portal.datafordeler.dk/")
    assert client.post("/api/register-key/check").json()["state"] == "works"
    collector.wait(5)
    [home] = HomeStore(database).all()
    assert home.address_lookup is not None
