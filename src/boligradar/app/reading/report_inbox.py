"""Watches one folder that the user chooses, and suggests which home a new report belongs to.

The tool reads each new PDF file, but never changes or deletes one there. It reads page 1 only, with code. No
file goes to a model before the user confirms it, and then it counts as an added document.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import threading
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from boligradar.app.reading.document_desk import DocumentDesk
from boligradar.app.storage.database import Database
from boligradar.app.storage.document_files import NotReadable, first_page_text
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.search_store import SearchStore
from boligradar.model import (
    DocumentKind,
    Home,
    HomeType,
    ReportPart,
    Sentence,
    Status,
    TextKey,
    in_english,
    sentence,
)
from boligradar.reports import names_address, names_parcel, read_first_page

_LARGEST = 60_000_000  # bytes, as for a file that the user adds on the page
_HOW_TO_ALLOW = (
    "On a Mac, allow it in System Settings, Privacy & Security, Files and Folders, or choose another folder."
)

# The folder that the box holds until the user chooses another. "Watch" makes it when it is not there.
DEFAULT_FOLDER = "~/Downloads/boligradar-reports"
_MOST_WAIT = 300  # seconds while the window of the system stays open


class ReportSuggestion(BaseModel):
    """What code read on page 1 of a file in the folder."""

    kind: DocumentKind | None  # None when page 1 does not say
    homes: list[int]  # the homes whose address or parcel page 1 names, the best first
    period_start: date | None
    period_end: date | None
    problem: Sentence | None = None  # why code could not read the file, such as a password


class WaitingFile(BaseModel):
    """A file in the folder that waits for the user."""

    id: int
    name: str
    found: datetime
    suggestion: ReportSuggestion


class HomeChoice(BaseModel):
    """A home that the user can give a file to."""

    id: int
    street: str
    postcode: str
    is_apartment: bool  # then the user says whether a report is about the apartment or the common property


class Waiting(BaseModel):
    files: list[WaitingFile]
    homes: list[HomeChoice]  # the homes for sale that a search follows, by address
    problem: str | None = None  # why the tool cannot look in the folder


class NotWaiting(Exception):
    """The file is no longer waiting: it was added or ignored, or it is gone."""

    def __init__(self, why: Sentence) -> None:
        super().__init__(in_english(why))
        self.why = why


class ReportInbox:
    def __init__(
        self,
        database: Database,
        homes: HomeStore,
        searches: SearchStore,
        desk: DocumentDesk,
        clock: Callable[[], datetime] = now,
    ) -> None:
        self._database = database
        self._homes = homes
        self._searches = searches
        self._desk = desk
        self._clock = clock
        self._scanning = threading.Lock()

    @property
    def folder(self) -> Path | None:
        with self._database.connect() as db:
            row = db.execute("SELECT path FROM report_folder").fetchone()
        return Path(row["path"]) if row else None

    def watch(self, folder: Path | None) -> Sentence | None:
        """Watch this folder, or none. Makes the default folder when it is not there.

        Raises NotADirectoryError for a folder that is not there and that Boligradar does not make. Gives a
        sentence for the page when it made the folder.
        """
        made: Sentence | None = None
        if folder is not None and not folder.is_dir():
            if folder != Path(DEFAULT_FOLDER).expanduser():
                raise NotADirectoryError(f"{folder} is no folder on this computer.")
            folder.mkdir(parents=True, exist_ok=True)
            made = sentence(TextKey.REPORTS_FOLDER_MADE)
        with self._database.connect() as db:
            db.execute("DELETE FROM report_folder")
            if folder is not None:
                db.execute("INSERT INTO report_folder (id, path) VALUES (1, ?)", (str(folder.resolve()),))
        return made

    def waiting(self) -> Waiting:
        """Read the new files of the folder, and give all files that wait for the user."""
        homes = self._homes_for_sale()
        with self._scanning:  # Two tabs can ask at once, and each new file has one row.
            problem = self._scan(homes)
        with self._database.connect() as db:
            rows = db.execute("SELECT * FROM report_files WHERE state = 'waiting' ORDER BY id").fetchall()
        files = [
            WaitingFile(
                id=row["id"],
                name=Path(row["path"]).name,
                found=datetime.fromisoformat(row["found"]),
                suggestion=ReportSuggestion.model_validate_json(row["suggestion"]),
            )
            for row in rows
            if os.path.isfile(row["path"])
        ]
        choices = [
            HomeChoice(
                id=home.id,
                street=home.address.street,
                postcode=home.address.postcode,
                is_apartment=home.home_type is HomeType.APARTMENT,
            )
            for home in sorted(homes, key=lambda one: (one.address.postcode, one.address.street))
        ]
        return Waiting(files=files, homes=choices if files else [], problem=problem)

    def confirm(self, file_id: int, home_id: int, kind: DocumentKind, part: ReportPart | None) -> int:
        """Add the file to the home, as a copy. Raises NotWaiting, LookupError for a home that is not there,
        and NotReadable."""
        row = self._waiting_row(file_id)
        home = self._homes.get(home_id)
        if home is None:
            raise LookupError("There is no such home.")
        path = Path(row["path"])
        try:
            data = path.read_bytes()  # a copy, so that a later change of the file does not change ours
        except OSError as error:
            raise NotWaiting(sentence(TextKey.ERROR_FILE_GONE_FROM_FOLDER, path.name)) from error
        document_id = self._desk.add(home.id, kind, path.name, data, part=_part(home, part))
        self._set(file_id, "added")
        return document_id

    def ignore(self, file_id: int) -> None:
        """The file is not shown again. Raises NotWaiting."""
        self._waiting_row(file_id)
        self._set(file_id, "ignored")

    def _scan(self, homes: list[Home]) -> str | None:
        """Read the files of the folder that are new or changed. Gives why it cannot look there."""
        folder = self.folder
        if folder is None:
            return None
        try:
            paths = sorted(folder.iterdir())
        except PermissionError:
            return f"This computer does not let Boligradar read {folder}. {_HOW_TO_ALLOW}"
        except OSError:
            return f"{folder} is no longer there. Choose another folder."
        with self._database.connect() as db:
            known = {
                (row["path"], row["size"], row["modified"])
                for row in db.execute("SELECT path, size, modified FROM report_files")
            }
        for path in paths:
            if path.suffix.casefold() != ".pdf" or not os.path.isfile(path):
                continue
            try:
                stat = path.stat()
            except OSError:  # It has gone since we listed the folder.
                continue
            modified = datetime.fromtimestamp(stat.st_mtime).isoformat()
            if (str(path), stat.st_size, modified) in known:
                continue
            suggestion = _suggest(path, stat.st_size, homes)
            with self._database.connect() as db:
                # The file as it was before, such as one that was half written, waits no longer.
                db.execute("DELETE FROM report_files WHERE path = ? AND state = 'waiting'", (str(path),))
                db.execute(
                    """INSERT INTO report_files (path, size, modified, found, state, suggestion)
                    VALUES (?, ?, ?, ?, 'waiting', ?)""",
                    (
                        str(path),
                        stat.st_size,
                        modified,
                        self._clock().isoformat(),
                        suggestion.model_dump_json(),
                    ),
                )
        return None

    def _homes_for_sale(self) -> list[Home]:
        return [home for home in self._searches.followed(self._homes.all()) if home.status is Status.FOR_SALE]

    def _waiting_row(self, file_id: int) -> dict[str, str]:
        with self._database.connect() as db:
            row = db.execute(
                "SELECT path, suggestion FROM report_files WHERE id = ? AND state = 'waiting'", (file_id,)
            ).fetchone()
        if row is None:
            raise NotWaiting(sentence(TextKey.ERROR_NOT_WAITING))
        return {"path": row["path"], "suggestion": row["suggestion"]}

    def _set(self, file_id: int, state: Literal["added", "ignored"]) -> None:
        with self._database.connect() as db:
            db.execute("UPDATE report_files SET state = ? WHERE id = ?", (state, file_id))


def _suggest(path: Path, size: int, homes: list[Home]) -> ReportSuggestion:
    empty = ReportSuggestion(kind=None, homes=[], period_start=None, period_end=None)
    if size > _LARGEST:
        return empty.model_copy(update={"problem": sentence(TextKey.ERROR_FILE_TOO_LARGE)})
    try:
        text = first_page_text(path.read_bytes())
    except (OSError, NotReadable) as error:
        logging.getLogger(__name__).info(
            "cannot read page 1 of a file in the folder: %s", type(error).__name__
        )
        return empty.model_copy(update={"problem": error.why if isinstance(error, NotReadable) else None})
    page = read_first_page(text)
    by_address = [home.id for home in homes if names_address(text, home.address)]
    by_parcel = [
        home.id
        for home in homes
        if home.id not in by_address
        and (found := home.surroundings.property)
        and found.found
        and names_parcel(text, found.found.parcels)
    ]
    return ReportSuggestion(
        kind=page.kind,
        homes=by_address + by_parcel,
        period_start=page.period[0],
        period_end=page.period[1],
    )


def _part(home: Home, part: ReportPart | None) -> ReportPart | None:
    """Only an apartment has a part: the apartment itself or the common property."""
    if home.home_type is not HomeType.APARTMENT:
        return None
    return part or ReportPart.HOME


def can_choose_folder() -> bool:
    """Whether this computer has a program that opens the folder window of the system."""
    return _picker() is not None


def choose_folder() -> Path | None:
    """Opens the folder window of the system and waits for the user, at most 5 minutes.

    Gives the chosen folder, or None when the user cancels. Raises OSError when the window fails. Under
    `autostart`, the window comes to the front, because the picker asks the system to activate itself.
    """
    program = _picker()
    if program is None:
        raise OSError("no program on this computer opens a folder window")
    try:
        answer = subprocess.run(program, capture_output=True, text=True, timeout=_MOST_WAIT, check=True)
    except subprocess.TimeoutExpired as error:
        raise OSError("the folder window stayed open for too long") from error
    except subprocess.CalledProcessError as error:
        # A window that the user closes says so in its output, in words or in a code.
        said = f"{error.stderr} {error.stdout}".casefold()
        if "cancel" in said or "afbrudt" in said or "user canceled" in said or error.returncode == 1:
            return None
        raise OSError(error.stderr.strip() or f"the folder window failed ({error.returncode})") from error
    chosen = answer.stdout.strip()
    return Path(chosen) if chosen else None


def _picker() -> list[str] | None:
    """The program that opens the folder window, with its arguments. None without one."""
    if sys.platform == "darwin" and (osascript := shutil.which("osascript")):
        # "System Events" owns the window under a LaunchAgent, and "activate" brings it to the front.
        return [
            osascript,
            "-e",
            'tell application "System Events" to activate',
            "-e",
            "POSIX path of (choose folder)",
        ]
    for program, arguments in (
        ("zenity", ["--file-selection", "--directory"]),
        ("kdialog", ["--getexistingdirectory"]),
    ):
        if found := shutil.which(program):
            return [found, *arguments]
    return None
