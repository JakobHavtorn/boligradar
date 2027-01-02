import json
import sqlite3

import pytest
from tests.app.fake_source import AREA, listing
from tests.homes import carport, garage

from boligradar.app.storage.database import Database, DatabaseTooNew, migrations, newest
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.model import ListingFields


def test_new_database_has_the_latest_version(database):
    assert database.version == newest()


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


def test_the_migration_of_a_sibling_number_still_runs(tmp_path):
    """A database can hold a number that this branch does not know, because a sibling branch of the
    stack owns it. The migrations above that number still run; none is skipped."""
    file = tmp_path / "homes.sqlite3"
    below = [one for one in migrations() if one[0] < newest()]
    with sqlite3.connect(file) as db:
        for version, sql in below:
            db.executescript(f"{sql}; PRAGMA user_version = {version};")
        # A sibling branch applied its own migration, which this branch does not have.
        db.execute(f"PRAGMA user_version = {below[-1][0] + 1}")
    db.close()
    assert Database(file).version == newest()


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ({"garage_area": "24", "carport_area": "18.5"}, (garage(24), carport("18.5"))),
        ({"garage_area": None, "carport_area": "12"}, (carport(12),)),
        ({"garage_area": None, "carport_area": None}, None),
    ],
)
def test_a_stored_garage_and_carport_become_a_list(tmp_path, old, new):
    file = tmp_path / "homes.sqlite3"
    with sqlite3.connect(file) as db:
        for version, sql in migrations()[:7]:
            db.executescript(f"{sql}; PRAGMA user_version = {version};")
        fields = json.dumps({"price": "1000", "latitude": 56.15, **old, "posted": None})
        db.execute("INSERT INTO homes VALUES (1, 'Prøvevej 1', '8000', 'Aarhus C', 'house')")
        db.execute(
            """INSERT INTO listings (id, home_id, source, external_id, url, own, status, fields, list_fields,
                                     has_details, first_seen, updated)
            VALUES (1, 1, 'fake', '1', '', 1, 'for_sale', ?, ?, 1, '2026-01-01', '2026-01-01')""",
            (fields, fields),
        )
        db.execute("INSERT INTO snapshots VALUES (1, 1, '2026-01-01', 'for_sale', ?)", (fields,))
    db.close()
    homes = HomeStore(Database(file))
    [home] = homes.all()
    expected = ListingFields(price=1000, latitude=56.15, covered_parking=new)
    assert (home.fields, homes.snapshots(1)[1][0].fields) == (expected, expected)
    assert not home.is_read


def test_a_stored_history_knows_whether_the_page_was_read(tmp_path):
    file = tmp_path / "homes.sqlite3"
    with sqlite3.connect(file) as db:
        for version, sql in migrations()[:9]:
            db.executescript(f"{sql}; PRAGMA user_version = {version};")
        db.execute("INSERT INTO homes VALUES (1, 'Prøvevej 1', '8000', 'Aarhus C', 'house')")
        for number in (0, 1):
            db.execute(
                """INSERT INTO listings (id, home_id, source, external_id, url, own, status, fields,
                                         list_fields, has_details, first_seen, updated)
                VALUES (?1, 1, 'fake', ?1, '', 1, 'for_sale', '{}', '{}', ?1, '2026-01-01', '2026-01-01')""",
                (number,),
            )
            db.execute(
                """INSERT INTO snapshots (listing_id, taken, status, fields)
                VALUES (?, '2026-01-01', 'gone', '{}')""",
                (number,),
            )
    db.close()
    snapshots = HomeStore(Database(file)).snapshots(1)
    assert {key: one.is_read for key, [one] in snapshots.items()} == {0: False, 1: True}


def test_a_search_from_before_heating_keeps_the_meaning_of_its_budget(tmp_path):
    file = tmp_path / "homes.sqlite3"
    bodies = {
        1: '{"name": "A", "budget": {"max_monthly_cost": "20000"}}',
        2: '{"name": "B", "wishes": [{"field": "monthly_cost"}], "budget": {"max_monthly_cost": null}}',
        3: '{"name": "C", "budget": {"max_monthly_cost": null}}',
    }
    with sqlite3.connect(file) as db:
        for version, sql in migrations()[:15]:
            db.executescript(f"{sql}; PRAGMA user_version = {version};")
        db.executemany("INSERT INTO searches VALUES (?, ?)", bodies.items())
    db.close()
    with Database(file).connect() as db:
        rows = db.execute("SELECT id, body FROM searches").fetchall()
    stored = {number: json.loads(body)["budget"].get("counts_heating", True) for number, body in rows}
    assert stored == {1: False, 2: False, 3: True}
