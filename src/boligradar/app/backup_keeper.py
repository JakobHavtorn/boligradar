"""Makes a backup each day while the tool runs, and tells the page how old the last one is."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter
from pydantic import BaseModel

from boligradar.app.storage.backup import (
    BACKUP_FOLDER,
    SECOND_FOLDER,
    BackupError,
    BackupFolder,
    Reason,
    back_up,
    has_data,
    last_change,
)
from boligradar.app.storage.home_store import now
from boligradar.app.work import Worker, in_words
from boligradar.model import Sentence, TextKey, unkeyed

_LOOK_EVERY = 900.0  # seconds
_LATE = timedelta(days=7)
_SECOND_COPY = "second-copy"  # the time of the newest backup that the second folder has


class BackupView(BaseModel):
    last_made: datetime | None
    problem: Sentence | None  # why the last try failed
    is_late: bool  # whether changes of more than a week have no backup
    has_second: bool  # whether the user chose a second folder
    second_made: datetime | None  # of the newest backup in the second folder
    second_problem: Sentence | None
    second_is_late: bool


class BackupKeeper:
    def __init__(
        self, database: Path, second: Path | None = None, clock: Callable[[], datetime] = now
    ) -> None:
        self._database = database
        self._backups = BackupFolder(database.parent / BACKUP_FOLDER)
        self._second = second
        self._clock = clock
        self._problem: Sentence | None = None
        self._second_problem: Sentence | None = None
        self._worker = Worker("backups", self._step, on_fault=self._fail, every=_LOOK_EVERY)

    def start(self) -> None:
        """Work in the background, so that neither the start nor a collection waits."""
        self._worker.wake()

    def _step(self) -> bool:
        self.work()
        return False

    def _fail(self, error: Exception) -> None:
        self._problem = in_words(TextKey.ERROR_BACKUP_FAULT, error)

    def work(self) -> None:
        """Make today's backup when something has changed, and copy it to the second folder."""
        try:
            if self._is_due():
                back_up(self._database, Reason.DAILY, self._clock())
            self._problem = None
        except (BackupError, OSError, sqlite3.Error) as error:
            logging.getLogger(__name__).exception("the daily backup failed")
            self._problem = unkeyed(str(error))
        self.copy()

    def copy(self) -> Sentence | None:
        """Bring the second folder up to date. Returns why that failed."""
        self._second_problem = None
        if self._second is None:
            return None
        try:
            # We never make this folder. When a disk is not there, its place would fill with copies.
            if not self._second.is_dir():
                raise BackupError(f"The second folder for backups is not there: {self._second}")
            other = BackupFolder(self._second / SECOND_FOLDER)
            self._backups.copy_to(other)
            other.prune()
            if copies := other.all():
                made = copies[0].contents.made.isoformat()
                (self._backups.folder / _SECOND_COPY).write_text(made, encoding="utf-8")
        except (BackupError, OSError) as error:
            self._second_problem = unkeyed(str(error))
        return self._second_problem

    def view(self) -> BackupView:
        copies = self._backups.all()
        last = copies[0].contents.made if copies else None
        second = self._second_made() if self._second else None
        return BackupView(
            last_made=last,
            problem=self._problem,
            is_late=self._is_late(last) and last_change(self._database) > copies[0].contents.changed
            if copies
            else self._problem is not None,
            has_second=self._second is not None,
            second_made=second,
            second_problem=self._second_problem,
            second_is_late=self._second_problem is not None and self._is_late(second),
        )

    def _is_due(self) -> bool:
        copies = self._backups.all()
        if not copies:
            return has_data(self._database)
        last = copies[0].contents
        is_from_today = last.made.astimezone().date() == self._clock().astimezone().date()
        return not is_from_today and last_change(self._database) > last.changed

    def _is_late(self, last: datetime | None) -> bool:
        return last is None or self._clock() - last > _LATE

    def _second_made(self) -> datetime | None:
        try:
            return datetime.fromisoformat((self._backups.folder / _SECOND_COPY).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None


def backup_routes(keeper: BackupKeeper) -> APIRouter:
    routes = APIRouter(prefix="/api/backup")

    @routes.get("")
    def get_backup() -> BackupView:
        return keeper.view()

    return routes
