import pytest

from boligradar.app.database import Database


@pytest.fixture
def database(tmp_path):
    return Database(tmp_path / "test.sqlite3")
