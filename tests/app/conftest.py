from datetime import UTC, datetime, timedelta
from itertools import count

import pytest
from fastapi.testclient import TestClient
from tests.app.fake_source import AREA, listing

from boligradar.app.collecting.collect import collect
from boligradar.app.collecting.collector import Collector
from boligradar.app.collecting.read_pages import PageReading
from boligradar.app.collecting.source_list import Sources
from boligradar.app.demo.demo import InventedKey, InventedPostcodes, InventedRegister, InventedRoads
from boligradar.app.demo.demo_model import InventedSignIns
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.map_store import MapStore
from boligradar.app.storage.settings import Settings
from boligradar.app.web.api import Services, create_api
from boligradar.model import DEFAULT_HOME_TYPES


@pytest.fixture
def client(database, tmp_path):
    return TestClient(
        create_api(
            database,
            Settings(people=["Ea", "Bo"]),
            Collector(database, Sources({})),
            MapStore(tmp_path / "map.pmtiles"),
            InventedRoads(),
            Services(InventedRegister(), InventedPostcodes(), {"datafordeler": InventedKey()}),
            InventedSignIns(),
            tmp_path / "no-page",
        ),
        base_url="http://localhost:8765",
    )


@pytest.fixture
def save(database):
    def save(number, **changes):
        HomeStore(database).save_ref(listing(number, **changes), AREA, now())

    return save


@pytest.fixture
def run(database):
    """Collects from an index, one day later each time, with the pages of other agents."""
    days = count()

    def run(index, *agents, area=AREA, home_types=DEFAULT_HOME_TYPES):
        at = datetime(2026, 1, 1, tzinfo=UTC) + timedelta(days=next(days))
        readers = {reader.name: reader for reader in (index, *agents)}
        return collect(index, area, home_types, database, PageReading(readers, {}), clock=lambda: at)

    return run
