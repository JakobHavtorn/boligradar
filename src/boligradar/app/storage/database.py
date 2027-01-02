"""The SQLite database: opening and migrations. The `*_store` modules hold the queries."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from importlib import resources
from pathlib import Path

from boligradar.app.storage.backup import COLLECTING_LOCK, Reason, back_up


class DatabaseTooNew(Exception):
    """The file comes from a newer version of Boligradar."""


def migrations() -> list[tuple[int, str]]:
    """All migrations as (version, SQL), by their number, lowest first.

    A number can be missing, because a sibling branch of the stack owns it. Two migrations with one
    number, on the other hand, would both run, so that is a fault.
    """
    files = [
        f
        for f in resources.files("boligradar.app").joinpath("migrations").iterdir()
        if f.name.endswith(".sql")
    ]
    found = sorted((int(f.name.split("_")[0]), f.read_text(encoding="utf-8")) for f in files)
    if len({version for version, _ in found}) != len(found):
        raise RuntimeError(f"two migrations have the same number: {[version for version, _ in found]}")
    return found


def newest() -> int:
    """The highest number of a migration that this program knows."""
    return migrations()[-1][0]


class AlreadyCollecting(Exception):
    """Another collection runs, in this program or in another one."""

    def __init__(self) -> None:
        super().__init__("Another collection runs now. Wait until it ends.")


class Database:
    """Opens a connection per unit of work, so threads never share one."""

    def __init__(self, file: Path, *, read_only: bool = False) -> None:
        """`read_only` needs a file that another program has brought up to date."""
        self._file = file
        self._address = f"{file.absolute().as_uri()}?mode={'ro' if read_only else 'rwc'}"
        if read_only:
            if self.version != newest():
                raise RuntimeError(f"{file} has version {self.version}")
        else:
            file.parent.mkdir(parents=True, exist_ok=True)
            self._migrate()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """One transaction: committed at the end, rolled back on an error."""
        connection = sqlite3.connect(self._address, timeout=30, uri=True)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            with connection:
                yield connection
        finally:
            connection.close()

    @contextmanager
    def collecting(self) -> Iterator[None]:
        """Holds the right to collect. The system gives it back when the program stops, however it stops."""
        lock = sqlite3.connect(self._file.with_name(COLLECTING_LOCK), timeout=0, isolation_level=None)
        try:
            try:
                lock.execute("BEGIN EXCLUSIVE")
            except sqlite3.OperationalError as error:
                raise AlreadyCollecting from error
            yield
        finally:
            lock.close()

    @property
    def folder(self) -> Path:
        return self._file.parent

    def watch(self) -> ChangeWatch:
        return ChangeWatch(self._address)

    def _migrate(self) -> None:
        """Apply each migration whose number the database does not have yet, lowest first.

        A database can hold a number that this branch does not know, such as the migration of a
        sibling, and the numbers below it still run only when they are due.
        """
        with self.connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            current: int = db.execute("PRAGMA user_version").fetchone()[0]
        if current > newest():
            raise DatabaseTooNew(f"{self._file} has version {current}, but this program knows {newest()}")
        if 0 < current < newest():
            back_up(self._file, Reason.MIGRATION, datetime.now(UTC))  # When this fails, nothing is migrated.
        for version, sql in migrations():
            if version <= current:
                continue
            with self.connect() as db:
                db.executescript(f"BEGIN; {sql}; PRAGMA user_version = {version}; COMMIT;")

    @property
    def version(self) -> int:
        with self.connect() as db:
            return int(db.execute("PRAGMA user_version").fetchone()[0])


class ChangeWatch:
    """Tells whether anyone changed the database since the last question. Use it from one thread at a time."""

    def __init__(self, address: str) -> None:
        # SQLite counts the changes that other connections make, so this one stays open and never writes.
        self._connection = sqlite3.connect(address, check_same_thread=False, uri=True)
        self._seen: int | None = None

    def has_changed(self) -> bool:
        """True the first time, and after each change."""
        version = int(self._connection.execute("PRAGMA data_version").fetchone()[0])
        changed = version != self._seen
        self._seen = version
        return changed

    def __del__(self) -> None:
        self._connection.close()
