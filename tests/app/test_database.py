import sqlite3
from decimal import Decimal

import pytest

from boligradar.app.database import Database, DatabaseTooNew, migrations
from boligradar.app.demo import invented_listings


def test_new_database_has_the_latest_version(database):
    assert database.version == len(migrations())


def test_opening_again_keeps_the_homes(tmp_path):
    file = tmp_path / "homes.sqlite3"
    Database(file).save_listings(invented_listings(3))
    assert len(Database(file).homes()) == 3


def test_database_from_a_newer_program_is_refused(tmp_path):
    file = tmp_path / "homes.sqlite3"
    Database(file)
    with sqlite3.connect(file) as db:
        db.execute("PRAGMA user_version = 999")
    db.close()
    with pytest.raises(DatabaseTooNew):
        Database(file)


def test_a_known_listing_is_updated_and_not_repeated(database):
    [listing] = invented_listings(1)
    database.save_listings([listing])
    cheaper = listing.model_copy(update={"fields": listing.fields.model_copy(update={"price": Decimal(1)})})
    database.save_listings([cheaper])
    [home] = database.homes()
    assert home.fields.price == Decimal(1)


def test_a_missing_value_stays_missing(database):
    listings = invented_listings(60)
    database.save_listings(listings)
    missing = [listing.fields.rooms is None for listing in listings]
    assert any(missing)
    assert [home.fields.rooms is None for home in database.homes()] == missing
