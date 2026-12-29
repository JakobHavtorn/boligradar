"""Copies of the user's data, and the way back to one.

A backup is a folder with the database, the settings and a list of what is in it. The documents of all
backups lie beside them, each once, under the hash of its content. This module opens the database file itself
and not through `Database`, because `Database` makes a backup before it migrates.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import NamedTuple

from pydantic import BaseModel, ValidationError

BACKUP_FOLDER = "backups"
# In a folder that the user chose, which can have other things too.
SECOND_FOLDER = "boligradar-backups"
RUNNING_LOCK = "running.lock"
COLLECTING_LOCK = "collecting.lock"

_DATABASE, _SETTINGS, _CONTENTS = "boligradar.sqlite3", "settings.toml", "contents.json"
_DOCUMENTS = "documents"  # the files that the user added, in the data folder
_POOL = "documents"  # in the folder with backups
_UNFINISHED = ".unfinished-"
_LEFT_OUT = ["keys", "map of Denmark", "roads", "small copies of photos"]
_DAYS = 14  # with an ordinary backup. Days without one do not count, so a holiday deletes nothing.
_MOST_BEFORE_CHANGE = 5
_SPARE = 200_000_000  # bytes that stay free on the disk


class BackupError(Exception):
    """No backup could be made or put back. The text is a sentence for the user."""


class DamagedDatabase(BackupError):
    """SQLite cannot read the whole file."""


class Reason(StrEnum):
    DAILY = "daily"
    ASKED = "asked"  # by the user
    MIGRATION = "migration"  # a new version of the program changes the database
    RESTORE = "restore"  # the user went back to another backup


_BEFORE_CHANGE = {Reason.MIGRATION, Reason.RESTORE}


class Contents(BaseModel):
    made: datetime
    # When the data had last changed. A later change means that the backup is not up to date.
    changed: datetime = datetime.fromtimestamp(0, UTC)
    reason: Reason
    version: int  # of the database
    searches: int = 0
    rated_homes: int = 0
    is_damaged: bool = False  # a plain copy of files that SQLite cannot read. Nobody can go back to it.
    documents: dict[str, str] = {}  # the name in the pool of each document, by its file name
    left_out: list[str] = _LEFT_OUT


class Backup(NamedTuple):
    folder: Path
    contents: Contents

    @property
    def size(self) -> int:
        """In bytes, without the documents."""
        return sum(file.stat().st_size for file in self.folder.iterdir())


class BackupFolder:
    """All backups in one place."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def all(self) -> list[Backup]:
        """The newest first. A folder that is no backup is left out."""
        found = []
        for file in self.folder.glob(f"[!.]*/{_CONTENTS}"):
            try:
                found.append(Backup(file.parent, Contents.model_validate_json(file.read_bytes())))
            except (OSError, ValidationError):
                continue
        return sorted(found, key=lambda one: (one.contents.made, one.folder.name), reverse=True)

    def make(self, database: Path, reason: Reason, at: datetime) -> Backup:
        """Copy the database, and the settings and documents beside it.

        Raises BackupError, and DamagedDatabase when the copy is not whole. Then nothing is stored.
        """
        with self._new(at, database) as new:
            file = new / _DATABASE
            _copy_database(database, file)
            contents = _describe(file, at, reason)
            # Not before the copy: SQLite can move its log into the file when the copy closes it.
            contents.changed = last_change(database)
            return self._finish(new, database.parent, contents)

    def keep_damaged(self, database: Path, at: datetime) -> Backup:
        """Copy the files of a database that SQLite cannot read, so that somebody can still try."""
        with self._new(at, database) as new:
            for file in _files_of(database):
                shutil.copyfile(file, new / file.name.replace(database.name, _DATABASE, 1))
            contents = Contents(made=at, reason=Reason.RESTORE, version=0, is_damaged=True)
            return self._finish(new, database.parent, contents)

    def copy_to(self, other: BackupFolder) -> None:
        """Give another folder the backups that it does not have."""
        known = {one.folder.name for one in other.all()}
        for one in reversed(self.all()):
            if one.folder.name in known:
                continue
            _need_space(other.folder, one.size)
            other._prepare()
            for name in set(one.contents.documents.values()):
                other._add_to_pool(self.folder / _POOL / name, name)
            new = other.folder / f"{_UNFINISHED}{one.folder.name}"
            shutil.rmtree(new, ignore_errors=True)
            shutil.copytree(one.folder, new)
            new.rename(other.folder / one.folder.name)

    def document(self, name: str) -> Path:
        return self.folder / _POOL / name

    def prune(self) -> None:
        """Delete old backups, and the documents that no backup has any more."""
        kept: list[Backup] = []
        days: set[object] = set()
        before_change = 0
        for one in self.all():
            if one.contents.reason in _BEFORE_CHANGE:
                before_change += 1
                is_kept = before_change <= _MOST_BEFORE_CHANGE
            else:
                day = one.contents.made.astimezone().date()
                is_kept = day in days or len(days) < _DAYS
                if is_kept:
                    days.add(day)
            if is_kept:
                kept.append(one)
            else:
                shutil.rmtree(one.folder)
        needed = {name for one in kept for name in one.contents.documents.values()}
        for file in (self.folder / _POOL).glob("*"):
            if file.name not in needed:
                file.unlink()

    def _prepare(self) -> None:
        # The copies have budgets, notes and names, so only this user can read them.
        self.folder.mkdir(parents=True, exist_ok=True)
        self.folder.chmod(0o700)

    @contextmanager
    def _new(self, at: datetime, database: Path) -> Iterator[Path]:
        """A folder that is no backup yet. It goes away unless `_finish` renames it."""
        _need_space(self.folder.parent, sum(file.stat().st_size for file in _files_of(database)))
        name = first = f"{at.astimezone(UTC):%Y-%m-%dT%H-%M-%S}Z"
        number = 1
        while (self.folder / name).exists():
            number += 1
            name = f"{first}-{number}"
        new = self.folder / f"{_UNFINISHED}{name}"
        try:
            self._prepare()
            new.mkdir(mode=0o700)
            yield new
        except (OSError, sqlite3.OperationalError) as error:
            raise BackupError(f"No backup could be made: {error}.") from error
        finally:
            shutil.rmtree(new, ignore_errors=True)

    def _finish(self, new: Path, data: Path, contents: Contents) -> Backup:
        if (data / _SETTINGS).exists():
            shutil.copyfile(data / _SETTINGS, new / _SETTINGS)
        for file in sorted((data / _DOCUMENTS).glob("*")):
            if file.is_file():
                name = f"{hashlib.sha256(file.read_bytes()).hexdigest()}{file.suffix}"
                self._add_to_pool(file, name)
                contents.documents[file.name] = name
        (new / _CONTENTS).write_text(contents.model_dump_json(indent=2), encoding="utf-8")
        for file in new.iterdir():
            file.chmod(0o600)
        done = self.folder / new.name.removeprefix(_UNFINISHED)
        new.rename(done)
        return Backup(done, contents)

    def _add_to_pool(self, file: Path, name: str) -> None:
        target = self.document(name)
        if target.exists():
            return
        target.parent.mkdir(mode=0o700, exist_ok=True)
        half = target.with_name(f"{_UNFINISHED}{name}")
        shutil.copyfile(file, half)
        half.chmod(0o600)
        half.replace(target)


def back_up(database: Path, reason: Reason, at: datetime) -> Backup:
    """Make a backup in the data folder, and delete the ones that are too old. Raises BackupError."""
    backups = BackupFolder(database.parent / BACKUP_FOLDER)
    with held(database.parent / "backup.lock", "Another backup is being made. Try again.", wait=60):
        made = backups.make(database, reason, at)
        backups.prune()
    return made


def last_change(database: Path) -> datetime:
    """When the user's data last changed. An early time when there is none."""
    data = database.parent
    files = [*_files_of(database), data / _SETTINGS, data / _DOCUMENTS, *(data / _DOCUMENTS).glob("*")]
    return datetime.fromtimestamp(max([0, *(_changed(file) for file in files)]), UTC)


def has_data(database: Path) -> bool:
    """Whether there is anything to lose."""
    if not database.exists():
        return False
    with closing(sqlite3.connect(database, timeout=30)) as db:
        return any(_count(db, f"SELECT count(*) FROM {table}") for table in ("homes", "searches"))


def put_back(backup: Backup, source: BackupFolder, database: Path, known: int, at: datetime) -> Backup | None:
    """Replace the user's data with a backup, and give the backup of what was there.

    `known` is the newest version of the database that this program can read. Raises BackupError. Nothing
    has changed then, unless the text says that it stopped halfway.
    """
    data = database.parent
    if backup.contents.is_damaged:
        raise BackupError("This copy is of a damaged database, so one cannot go back to it.")
    if backup.contents.version > known:
        raise BackupError("This backup comes from a newer version of Boligradar. Update the program first.")
    with (
        held(data / RUNNING_LOCK, "Boligradar is running. Stop it first."),
        held(data / COLLECTING_LOCK, "A collection is running. Wait until it ends."),
    ):
        new = data / ".restoring"
        shutil.rmtree(new, ignore_errors=True)
        try:
            _need_space(data, backup.size)
            (new / _DOCUMENTS).mkdir(mode=0o700, parents=True)
            _copy_database(backup.folder / _DATABASE, new / _DATABASE)
            for name, stored in backup.contents.documents.items():
                shutil.copyfile(source.document(stored), new / _DOCUMENTS / name)
            before = _keep_present(database, at)
        except (OSError, sqlite3.Error) as error:
            shutil.rmtree(new, ignore_errors=True)
            raise BackupError(f"The backup could not be put back: {error}. Nothing has changed.") from error
        except BackupError:
            shutil.rmtree(new, ignore_errors=True)
            raise
        try:
            _swap(new, backup, database)
        except OSError as error:
            where = f" What you had is in {before.folder}." if before else ""
            raise BackupError(
                f"Putting back the backup stopped halfway: {error}.{where} Try again."
            ) from error
    return before


@contextmanager
def held(file: Path, refusal: str, *, shared: bool = False, wait: float = 0) -> Iterator[None]:
    """Holds a lock. The system gives it back when the program stops, however it stops.

    Many can hold it with `shared`, and then nobody without it. Raises BackupError with `refusal`.
    """
    file.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(file, timeout=wait, isolation_level=None)) as lock:
        try:
            lock.execute("BEGIN" if shared else "BEGIN EXCLUSIVE")
            lock.execute("SELECT count(*) FROM sqlite_master").fetchone()
        except sqlite3.OperationalError as error:
            raise BackupError(refusal) from error
        yield


def _swap(new: Path, backup: Backup, database: Path) -> None:
    data = database.parent
    # The old log would be applied to the new file.
    for file in _files_of(database):
        if file != database:
            file.unlink()
    (new / _DATABASE).replace(database)
    if (backup.folder / _SETTINGS).exists():
        shutil.copyfile(backup.folder / _SETTINGS, data / _SETTINGS)
    if (data / _DOCUMENTS).exists():
        shutil.rmtree(data / _DOCUMENTS)
    if backup.contents.documents:
        (new / _DOCUMENTS).replace(data / _DOCUMENTS)
    shutil.rmtree(new, ignore_errors=True)


def _keep_present(database: Path, at: datetime) -> Backup | None:
    if not database.exists():
        return None
    # No old backup is deleted here: the user has just chosen one of them.
    backups = BackupFolder(database.parent / BACKUP_FOLDER)
    try:
        return backups.make(database, Reason.RESTORE, at)
    except DamagedDatabase:
        return backups.keep_damaged(database, at)


def _copy_database(source: Path, target: Path) -> None:
    """Copy with SQLite, because the newest changes can stand in a log beside the file. Raises BackupError."""
    try:
        with (
            closing(sqlite3.connect(source, timeout=30)) as old,
            closing(sqlite3.connect(target)) as new,
        ):
            old.backup(new)
            new.execute("PRAGMA journal_mode = DELETE")  # So that the copy is one file.
            [problem] = new.execute("PRAGMA integrity_check(1)").fetchone()
    except sqlite3.OperationalError:
        raise  # The disk is full, or the file is locked.
    except sqlite3.DatabaseError as error:
        raise DamagedDatabase(f"The database is damaged: {error}.") from error
    if problem != "ok":
        raise DamagedDatabase(f"The database is damaged: {problem}.")


def _describe(file: Path, at: datetime, reason: Reason) -> Contents:
    with closing(sqlite3.connect(file)) as db:
        return Contents(
            made=at,
            reason=reason,
            version=_count(db, "PRAGMA user_version"),
            searches=_count(db, "SELECT count(*) FROM searches"),
            rated_homes=_count(db, "SELECT count(DISTINCT home_id) FROM assessments")
            or _count(db, "SELECT count(DISTINCT home_id) FROM ratings"),  # a copy from before version 33
        )


def _count(db: sqlite3.Connection, question: str) -> int:
    try:
        return int(db.execute(question).fetchone()[0])
    except sqlite3.OperationalError:  # An old version has no such table.
        return 0


def _files_of(database: Path) -> list[Path]:
    """The database file, and the files that SQLite keeps beside it."""
    found: Iterable[Path] = (database.with_name(f"{database.name}{end}") for end in ("", "-wal", "-shm"))
    return [file for file in found if file.exists()]


def _changed(file: Path) -> float:
    try:
        found = file.stat()
    except FileNotFoundError:
        return 0
    # SQLite touches the index of the log when it only reads, and leaves an empty log.
    is_nothing = file.name.endswith("-shm") or (file.name.endswith("-wal") and not found.st_size)
    return 0 if is_nothing else found.st_mtime


def _need_space(folder: Path, size: int) -> None:
    while not folder.exists():
        folder = folder.parent
    if shutil.disk_usage(folder).free < size + _SPARE:
        raise BackupError(
            f"No backup could be made, because the disk with {os.fspath(folder)} is nearly full."
        )
