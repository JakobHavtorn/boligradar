import os
import shutil
import sqlite3
import stat
from collections import namedtuple
from datetime import UTC, datetime, timedelta

import pytest
from tests.app.fake_source import AREA, listing

from boligradar.app import cli
from boligradar.app.backup_keeper import BackupKeeper
from boligradar.app.storage import backup
from boligradar.app.storage.assessment_store import AssessmentStore, NewAssessment
from boligradar.app.storage.backup import (
    RUNNING_LOCK,
    BackupError,
    BackupFolder,
    DamagedDatabase,
    Reason,
    back_up,
    held,
    put_back,
)
from boligradar.app.storage.database import Database, migrations, newest
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.note_store import Notes, NoteStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.app.storage.settings import DATABASE_FILE, MAP_FILE, REGISTER_KEY_FILE, SETTINGS_FILE
from boligradar.app.storage.tag_store import TagStore
from boligradar.model import in_english, unkeyed
from boligradar.search.search import Search

NOW = datetime(2026, 6, 1, 12, tzinfo=UTC)
KNOWN = newest()


@pytest.fixture
def file(tmp_path):
    """The database of a user who has a search, and a home with an earlier price, a rating and a note."""
    file = tmp_path / "data" / DATABASE_FILE
    database = Database(file)
    fill(database)
    return file


def fill(database):
    search = SearchStore(database).add(Search(name="First"))
    homes = HomeStore(database)
    homes.save_ref(listing(1, price=2_000_000), AREA, NOW - timedelta(days=9))
    homes.save_ref(listing(1, price=1_900_000), AREA, NOW - timedelta(days=2))
    [home] = homes.all()
    AssessmentStore(database).add(search, home.id, NewAssessment(person="Ea", rating=2))
    NoteStore(database).save(home.id, Notes(text="By the sea"))
    tags = TagStore(database)
    tags.put(home.id, tags.all()[0].id)


def backups(file):
    return BackupFolder(file.parent / "backups")


def names(file):
    return [one.name for one in SearchStore(Database(file)).all().values()]


def prices(file):
    homes = HomeStore(Database(file))
    [home] = homes.all()
    [snapshots] = homes.snapshots(home.id).values()
    return [one.fields.price for one in snapshots]


def go_back(file, chosen, source=None):
    return put_back(chosen, source or backups(file), file, KNOWN, NOW)


def test_a_backup_has_all_that_the_user_made_and_no_key(file):
    data = file.parent
    (data / SETTINGS_FILE).write_text('people = ["Ea"]')
    (data / REGISTER_KEY_FILE).write_text("secret")
    (data / MAP_FILE).write_text("map")
    made = back_up(file, Reason.ASKED, NOW)
    assert {one.name for one in made.folder.iterdir()} == {DATABASE_FILE, SETTINGS_FILE, "contents.json"}
    assert (made.contents.version, made.contents.searches, made.contents.rated_homes) == (KNOWN, 1, 1)
    assert "keys" in made.contents.left_out
    assert backups(file).all() == [made]


def test_only_this_user_can_read_a_backup(file):
    made = back_up(file, Reason.ASKED, NOW)
    for one in [made.folder.parent, made.folder, *made.folder.iterdir()]:
        assert not stat.S_IMODE(one.stat().st_mode) & 0o077


def test_a_backup_has_changes_that_stand_only_in_the_log(file):
    with sqlite3.connect(file) as open_all_the_time:
        open_all_the_time.execute("SELECT count(*) FROM homes")  # So that SQLite really opens the file.
        SearchStore(Database(file)).add(Search(name="Second"))
        assert file.with_name(f"{DATABASE_FILE}-wal").stat().st_size
        assert back_up(file, Reason.ASKED, NOW).contents.searches == 2
    open_all_the_time.close()


def test_the_way_back_gives_all_again_and_keeps_what_was_there(file):
    data = file.parent
    (data / SETTINGS_FILE).write_text("people = ['Ea']")
    (data / "documents").mkdir()
    (data / "documents" / "1.pdf").write_text("report")
    made = back_up(file, Reason.ASKED, NOW)

    with Database(file).connect() as db:
        for table in ("searches", "assessments", "notes", "home_tags", "snapshots"):
            db.execute(f"DELETE FROM {table}")
    SearchStore(Database(file)).add(Search(name="Later"))
    (data / SETTINGS_FILE).write_text("people = ['Bo']")
    (data / "documents" / "1.pdf").write_text("another report")
    (data / "documents" / "2.pdf").write_text("new")

    before = go_back(file, made)
    assert names(file) == ["First"]
    assert prices(file) == [2_000_000, 1_900_000]
    [home] = HomeStore(Database(file)).all()
    [search] = SearchStore(Database(file)).all()
    assert [one.rating for one in AssessmentStore(Database(file)).of_home(search, home.id)] == [2]
    assert NoteStore(Database(file)).get(home.id).text == "By the sea"
    assert TagStore(Database(file)).of_homes() == {home.id: [1]}
    assert "Ea" in (data / SETTINGS_FILE).read_text()
    assert {one.name: one.read_text() for one in (data / "documents").iterdir()} == {"1.pdf": "report"}

    go_back(file, before)
    assert names(file) == ["Later"]
    assert {one.name for one in (data / "documents").iterdir()} == {"1.pdf", "2.pdf"}


def old_database(file, version):
    file.parent.mkdir(parents=True)
    with sqlite3.connect(file) as db:
        for number, sql in (one for one in migrations() if one[0] <= version):
            db.executescript(f"{sql}; PRAGMA user_version = {number};")
        db.execute("INSERT INTO homes VALUES (1, 'Prøvevej 1', '8000', 'Aarhus C', 'house')")
    db.close()


def test_a_migration_comes_after_a_backup_and_can_be_undone(tmp_path):
    file = tmp_path / "data" / DATABASE_FILE
    old_database(file, 7)
    assert Database(file).version == KNOWN
    [made] = backups(file).all()
    assert (made.contents.reason, made.contents.version) == (Reason.MIGRATION, 7)
    go_back(file, made)
    with sqlite3.connect(file) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (7,)
    db.close()
    assert Database(file).version == KNOWN


def test_nothing_is_migrated_without_a_backup(tmp_path, monkeypatch, capsys):
    file = tmp_path / "data" / DATABASE_FILE
    old_database(file, 7)
    usage = namedtuple("usage", "total used free")
    monkeypatch.setattr(shutil, "disk_usage", lambda folder: usage(1, 1, 1))
    assert cli.main(["--data", str(file.parent), "demo", "--count", "1"]) == 1
    assert "nearly full" in capsys.readouterr().err
    with sqlite3.connect(file) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (7,)
    db.close()
    assert not backups(file).all()


def test_a_new_database_and_an_opened_one_need_no_backup(file):
    Database(file)
    assert not (file.parent / "backups").exists()


def test_a_copy_that_stops_halfway_is_no_backup(file, monkeypatch):
    def fail(*arguments):
        raise OSError("No space left on device")

    monkeypatch.setattr(backup, "_describe", fail)
    with pytest.raises(BackupError, match="No space left"):
        back_up(file, Reason.DAILY, NOW)
    assert list((file.parent / "backups").iterdir()) == []


def damage(file):
    content = bytearray(file.read_bytes())
    content[4096:] = b"x" * (len(content) - 4096)
    file.write_bytes(content)


def test_one_can_go_back_from_a_damaged_database(file):
    made = back_up(file, Reason.DAILY, NOW)
    damage(file)
    with pytest.raises(DamagedDatabase):
        back_up(file, Reason.DAILY, NOW + timedelta(days=1))
    before = go_back(file, made)
    assert names(file) == ["First"]
    assert before.contents.is_damaged
    assert (before.folder / DATABASE_FILE).exists()
    with pytest.raises(BackupError, match="damaged"):
        go_back(file, before)


def test_a_damaged_backup_changes_nothing(file):
    made = back_up(file, Reason.DAILY, NOW)
    damage(made.folder / DATABASE_FILE)
    with pytest.raises(BackupError):
        go_back(file, made)
    assert names(file) == ["First"]
    assert not (file.parent / ".restoring").exists()


def test_a_backup_from_a_newer_program_is_refused(file):
    made = back_up(file, Reason.DAILY, NOW)
    with pytest.raises(BackupError, match="newer version"):
        put_back(made, backups(file), file, KNOWN - 1, NOW)


def test_nobody_goes_back_while_the_tool_runs(file):
    made = back_up(file, Reason.DAILY, NOW)
    lock = file.parent / RUNNING_LOCK
    with (
        held(lock, "", shared=True),
        held(lock, "", shared=True),
        pytest.raises(BackupError, match="Stop it first"),
    ):
        go_back(file, made)
    with Database(file).collecting(), pytest.raises(BackupError, match="collection"):
        go_back(file, made)
    go_back(file, made)


def test_old_backups_go_but_a_holiday_deletes_none(file):
    folder = backups(file)
    for days in (*range(10), *range(40, 50)):
        folder.make(file, Reason.DAILY, NOW - timedelta(days=days))
    for days in range(60, 67):
        folder.make(file, Reason.MIGRATION, NOW - timedelta(days=days))
    folder.prune()
    ages = [(NOW - one.contents.made).days for one in folder.all()]
    assert ages == [*range(10), *range(40, 44), *range(60, 65)]


def test_a_document_is_stored_once_and_goes_with_its_last_backup(file):
    documents = file.parent / "documents"
    documents.mkdir()
    (documents / "1.pdf").write_text("report")
    folder = backups(file)
    first = folder.make(file, Reason.DAILY, NOW)
    second = folder.make(file, Reason.DAILY, NOW + timedelta(days=1))
    [stored] = (folder.folder / "documents").iterdir()
    assert first.contents.documents == second.contents.documents == {"1.pdf": stored.name}
    shutil.rmtree(first.folder)
    folder.prune()
    assert stored.exists()
    shutil.rmtree(second.folder)
    folder.prune()
    assert not stored.exists()


@pytest.fixture
def clock():
    class Clock:
        time = now()

        def __call__(self):
            return self.time

    return Clock()


def test_the_keeper_makes_one_backup_a_day_when_something_has_changed(file, clock):
    keeper = BackupKeeper(file, clock=clock)
    keeper.work()
    keeper.work()
    assert len(backups(file).all()) == 1
    clock.time += timedelta(days=1)
    keeper.work()
    assert len(backups(file).all()) == 1  # Nothing has changed.
    clock.time += timedelta(days=1)
    SearchStore(Database(file)).add(Search(name="Second"))
    set_changed(file, clock.time)
    keeper.work()
    assert [one.contents.searches for one in backups(file).all()] == [2, 1]
    assert keeper.view().last_made == clock.time


def set_changed(file, at):
    os.utime(file, (at.timestamp(), at.timestamp()))


def test_the_keeper_leaves_an_empty_database_alone(database, tmp_path):
    BackupKeeper(tmp_path / "test.sqlite3").work()
    assert not (tmp_path / "backups").exists()


def test_the_page_hears_when_backups_fail_for_a_week(file, clock, monkeypatch):
    keeper = BackupKeeper(file, clock=clock)
    keeper.work()
    damage(file)
    for days, is_late in ((1, False), (8, True)):
        clock.time += timedelta(days=days)
        set_changed(file, clock.time)
        keeper.work()
        assert "damaged" in in_english(keeper.view().problem or unkeyed(""))
        assert keeper.view().is_late is is_late


def test_the_second_folder_gets_the_same_backups(file, tmp_path, clock):
    second = tmp_path / "disk"
    keeper = BackupKeeper(file, second, clock)
    (file.parent / "documents").mkdir()
    (file.parent / "documents" / "1.pdf").write_text("report")
    keeper.work()
    view = keeper.view()
    assert not second.exists()  # The disk is not there, and we make no folder in its place.
    assert (view.is_late, view.second_is_late, view.second_made) == (False, True, None)
    assert "not there" in in_english(view.second_problem or unkeyed(""))

    second.mkdir()
    keeper.work()
    view = keeper.view()
    assert (view.second_is_late, view.second_problem, view.second_made) == (False, None, clock.time)

    # Another computer, or the same one with an empty data folder.
    other = tmp_path / "new" / DATABASE_FILE
    place = BackupFolder(second / "boligradar-backups")
    assert go_back(other, place.all()[0], place) is None
    assert names(other) == ["First"]
    assert (other.parent / "documents" / "1.pdf").read_text() == "report"

    shutil.rmtree(second)
    keeper.work()
    assert not keeper.view().second_is_late  # It has been away for less than a week.


def test_the_commands_make_a_backup_and_go_back(file, capsys, monkeypatch):
    def run(*arguments):
        code = cli.main(["--data", str(file.parent), *arguments])
        return code, capsys.readouterr()

    code, said = run("backup")
    assert code == 0
    assert "does not have: keys" in said.out
    SearchStore(Database(file)).add(Search(name="Second"))

    code, said = run("restore")  # Without a terminal, it only shows the list.
    assert code == 0
    assert "searches: 1, rated homes: 1 (you asked for it)" in said.out
    assert names(file) == ["First", "Second"]

    assert run("restore", "7")[0] == 1
    assert run("restore", "1")[0] == 0
    assert names(file) == ["First"]

    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda question: "")
    assert run("restore")[0] == 1
    monkeypatch.setattr("builtins.input", lambda question: "1")
    assert run("restore")[0] == 0
    assert names(file) == ["First", "Second"]
    assert run("restore", "1", "--from", str(file.parent / "nowhere"))[0] == 1


def test_a_backup_of_nothing_says_so(tmp_path, capsys):
    assert cli.main(["--data", str(tmp_path), "backup"]) == 1
    assert "no data yet" in capsys.readouterr().err
