"""`boligradar backup` and `boligradar restore`."""

from __future__ import annotations

import sys
from pathlib import Path

from boligradar.app.backup_keeper import BackupKeeper
from boligradar.app.storage.backup import (
    BACKUP_FOLDER,
    SECOND_FOLDER,
    Backup,
    BackupFolder,
    Reason,
    back_up,
    put_back,
)
from boligradar.app.storage.database import migrations
from boligradar.app.storage.home_store import now

_WHY = {
    Reason.DAILY: "daily",
    Reason.ASKED: "you asked for it",
    Reason.MIGRATION: "before an update of the database",
    Reason.RESTORE: "before you went back to another one",
}


def make_backup(database: Path, second: Path | None) -> int:
    if not database.exists():
        print("There is no data yet.", file=sys.stderr)
        return 1
    made = back_up(database, Reason.ASKED, now())
    print(f"The backup is in {made.folder}")
    print(f"It does not have: {', '.join(made.contents.left_out)}.")
    if problem := BackupKeeper(database, second).copy():
        print(problem, file=sys.stderr)
        return 1
    return 0


def list_backups(database: Path, place: Path | None) -> int:
    return 0 if _show(_folder(database, place)) else 1


def restore(database: Path, place: Path | None, number: int | None) -> int:
    """Go back to a backup by its number in the list. Without a number, show the list and ask."""
    source = _folder(database, place)
    found = source.all() if number is not None else _show(source)
    if number is None and found:
        number = _ask(len(found))
    if number is None:
        return 1
    if not 1 <= number <= len(found):
        print(f"There is no backup with number {number}.", file=sys.stderr)
        return 1
    chosen = found[number - 1]
    before = put_back(chosen, source, database, len(migrations()), now())
    print(f"Your data is as it was on {_moment(chosen)}.")
    if before:
        print(f"What you had until now is in {before.folder}")
    print("Keys, the map and the roads are not in a backup. On a new computer, add them again.")
    return 0


def _folder(database: Path, place: Path | None) -> BackupFolder:
    if place is None:
        return BackupFolder(database.parent / BACKUP_FOLDER)
    # The user names the folder of the settings, and the backups lie in a folder in it.
    inside = place.expanduser() / SECOND_FOLDER
    return BackupFolder(inside if inside.is_dir() else place.expanduser())


def _show(source: BackupFolder) -> list[Backup]:
    found = source.all()
    if not found:
        print(f"There is no backup in {source.folder}", file=sys.stderr)
    for number, one in enumerate(found, start=1):
        contents = one.contents
        what = (
            "a damaged database, one cannot go back to it"
            if contents.is_damaged
            else f"searches: {contents.searches}, rated homes: {contents.rated_homes}"
        )
        print(f"{number:>3}  {_moment(one)}  {one.size / 1e6:6.1f} MB  {what} ({_WHY[contents.reason]})")
    return found


def _ask(most: int) -> int | None:
    try:
        answer = input(f"Number of the backup to go back to, 1 to {most}. Press Enter to stop: ").strip()
    except EOFError:
        return None
    return int(answer) if answer.isdecimal() else None


def _moment(one: Backup) -> str:
    return f"{one.contents.made.astimezone():%Y-%m-%d %H:%M}"
