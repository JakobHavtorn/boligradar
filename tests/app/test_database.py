import sqlite3

import pytest
from tests.app.fake_source import AREA, listing

from boligradar.app.database import Database, DatabaseTooNew, migrations
from boligradar.app.home_store import HomeStore, now


def test_new_database_has_the_latest_version(database):
    assert database.version == len(migrations())


def test_opening_again_keeps_the_homes(tmp_path):
    file = tmp_path / "homes.sqlite3"
    HomeStore(Database(file)).save_ref(listing(1), AREA, now())
    assert len(HomeStore(Database(file)).all()) == 1


def test_database_from_a_newer_program_is_refused(tmp_path):
    file = tmp_path / "homes.sqlite3"
    Database(file)
    with sqlite3.connect(file) as db:
        db.execute("PRAGMA user_version = 999")
    db.close()
    with pytest.raises(DatabaseTooNew):
        Database(file)
