import pytest
from fastapi.testclient import TestClient
from tests.app.fake_source import AREA, listing

from boligradar.app.api import create_api
from boligradar.app.collector import Collector
from boligradar.app.home_store import HomeStore, now
from boligradar.app.settings import Settings


@pytest.fixture
def client(database, tmp_path):
    return TestClient(
        create_api(database, Settings(people=["Ea", "Bo"]), Collector(database, {}), tmp_path / "no-page"),
        base_url="http://localhost:8765",
    )


@pytest.fixture
def save(database):
    def save(number, **changes):
        HomeStore(database).save_ref(listing(number, **changes), AREA, now())

    return save
