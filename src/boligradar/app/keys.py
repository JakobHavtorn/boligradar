"""The keys that Boligradar can use: what each one is for, where it is, and when it ends.

To add a key, describe it in `KEYS`, and give the thing that asks its service to `Services.keys`.
"""

from __future__ import annotations

import os
import sqlite3
import threading
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import NamedTuple, Protocol

from boligradar.app.storage.database import Database
from boligradar.app.storage.home_store import now
from boligradar.app.storage.settings import DATAFORSYNINGEN_TOKEN_FILE, REGISTER_KEY_FILE
from boligradar.model import Sentence, TextKey, in_english, sentence
from boligradar.registers.datafordeler import KeyState

DATAFORDELER = "datafordeler"
DATAFORSYNINGEN = "dataforsyningen"
DEMO_KEYS = "demo-keys"  # a folder for invented keys, so that they never replace a real one
_NEW = ".new"  # the end of the name of the file with a key that waits to replace another one
_LONGEST = 1_000
_SHOWN = 4  # characters
_LEAST_TO_SHOW = 12  # A shorter key would show too much of itself.
_NOTE_USE_EVERY = timedelta(hours=1)
_WARN_BEFORE = timedelta(days=30)


class KeyKind(NamedTuple):
    id: str
    name: str
    file: str  # in the data folder
    without: str  # what does not work without it
    cost: str
    account_url: str  # where the user makes, sees and renews it
    guide_url: str
    steps: Sequence[str]  # how to get one
    wait: str | None = None  # what to know just after making one
    lasts_years: int | None = None  # after the day it was made
    lasts_days: int | None = None  # after the day it was made, for the short keys
    unused_months: int | None = None  # after which the service deletes it

    @property
    def asks_made(self) -> bool:
        """Whether the day when it was made tells when it ends."""
        return self.lasts_years is not None or self.lasts_days is not None


KEYS = [
    KeyKind(
        id=DATAFORDELER,
        name="Datafordeler",
        file=REGISTER_KEY_FILE,
        without=(
            "New homes are not on the map, you cannot draw a region, and there is nothing from the registers "
            "of buildings, land and valuations."
        ),
        cost="Free",
        account_url="https://portal.datafordeler.dk/hjem",
        guide_url=(
            "https://datafordeler.dk/media/jajckqtc/"
            "guide-til-brugeroprettelse-paa-datafordeler-administration.pdf"
        ),
        steps=(
            "Create a user on portal.datafordeler.dk. An e-mail address is enough.",
            "Create an IT-system there, and an API key for it.",
            "Copy the key at once, because the site shows it only one time.",
        ),
        wait="A new key works after about 15 minutes. Then press Test.",
        lasts_years=2,
    ),
    KeyKind(
        id=DATAFORSYNINGEN,
        name="Dataforsyningen",
        file=DATAFORSYNINGEN_TOKEN_FILE,
        without="The map has no aerial photos, and no switch for them.",
        cost="Free",
        account_url="https://auth.dataforsyningen.dk/manage/keys",
        guide_url="https://docs.dataforsyningen.dk/brugerstyring/brugerkonto",
        steps=(
            "Create a user on dataforsyningen.dk. It is free.",
            "Under API keys, create one and give it access to webservices.",
            "Copy the key at once, because the site shows it only one time.",
        ),
        wait=(
            "A key lasts 14 days on a user account, and up to 2 years under an organisation. "
            "Press Test when you have made a new one."
        ),
        # Since 30 November 2026 a key of a user account lasts 14 days (dataforsyningen.dk/help,
        # read on 2 January 2027), so the page warns when half of its life is over.
        lasts_days=14,
    ),
]


class KeyCheck(Protocol):
    """The thing that asks the service of a key."""

    def key_state(self, *, try_now: bool = False) -> KeyState:
        """Whether the key in the file works."""
        ...

    def try_key(self, key: str) -> KeyState:
        """Whether another key works. It asks the service one small question."""
        ...


class KeyProblem(Exception):
    """The key cannot be used. `why` is a sentence for the user."""

    def __init__(self, why: Sentence) -> None:
        super().__init__(in_english(why))
        self.why = why


class NewKey(NamedTuple):
    """A key that waits to replace the one in use."""

    state: KeyState
    tail: str | None


class Key(NamedTuple):
    kind: KeyKind
    state: KeyState
    tail: str | None  # the last characters
    added: datetime | None
    made: date | None
    worked: datetime | None
    ends: date | None
    is_ending: bool
    is_hidden: bool
    new: NewKey | None


class KeyDesk:
    def __init__(
        self,
        database: Database,
        folder: Path,
        checks: Mapping[str, KeyCheck],
        on_works: Callable[[], None],
        clock: Callable[[], datetime] = now,
        kinds: Sequence[KeyKind] = KEYS,
    ) -> None:
        """`on_works` runs when a test finds that a key works, to look up what had to wait for it."""
        self._database = database
        self._folder = folder
        # A demo can run on the data folder of the user, so it needs rows of its own too.
        self._rows = "demo:" if folder.name == DEMO_KEYS else ""
        self._checks = checks
        self._on_works = on_works
        self._clock = clock
        self._kinds = {one.id: one for one in kinds if one.id in checks}
        self._tried: dict[str, KeyState] = {}  # the new keys
        self._lock = threading.Lock()

    def all(self) -> list[Key]:
        return [self.get(id) for id in self._kinds]

    def get(self, id: str) -> Key:
        """It asks the service at most once an hour. Raises KeyError."""
        kind = self._kinds[id]
        key, new = self._read(kind.file), self._read(kind.file + _NEW)
        state = self._checks[id].key_state() if key else KeyState.MISSING
        if state is KeyState.WORKS:
            self._note_use(id)
        row = self._row(id) if key else None  # The dates of a key that is gone say nothing.
        made = date.fromisoformat(row["made"]) if row and row["made"] else None
        worked = _moment(row, "worked")
        ends = _end(kind, made, worked)
        hidden = self._row(id)
        return Key(
            kind=kind,
            state=state,
            tail=_tail(key),
            added=_moment(row, "added"),
            made=made,
            worked=worked,
            ends=ends,
            is_ending=ends is not None and ends - self._today() <= _warn_before(kind),
            is_hidden=bool(hidden and hidden["is_hidden"]),
            new=NewKey(self._tried.get(id, KeyState.UNKNOWN), _tail(new)) if new else None,
        )

    def add(self, id: str, key: str, made: date | None) -> Key:
        """Store a key and try it. While there is one already, the new one waits until it works."""
        kind = self._kinds[id]
        key = key.strip()
        if not key or len(key) > _LONGEST or not key.isprintable() or " " in key:
            raise KeyProblem(sentence(TextKey.ERROR_KEY_UNREADABLE))
        if made and made > self._today():
            raise KeyProblem(sentence(TextKey.ERROR_KEY_FUTURE))
        with self._lock:
            if self._read(kind.file) in (None, key):
                self._write(kind.file, key)
                self._set(id, added=self._clock().isoformat(), made=_text(made), worked=None, is_hidden=0)
            else:
                self._write(kind.file + _NEW, key)
                self._set(id, new_made=_text(made))
                self._tried.pop(id, None)
        return self.test(id)

    def test(self, id: str) -> Key:
        """Ask the service now, about the new key too. A new key that works replaces the old one."""
        kind = self._kinds[id]
        if new := self._read(kind.file + _NEW):
            self._tried[id] = self._checks[id].try_key(new)
            if self._tried[id] is KeyState.WORKS:
                self.use_new(id)
        if self._read(kind.file) and self._checks[id].key_state(try_now=True) is KeyState.WORKS:
            self._on_works()
        return self.get(id)

    def use_new(self, id: str) -> Key:
        """Let the new key replace the old one, also when it does not work yet."""
        kind = self._kinds[id]
        with self._lock:
            new = self._read(kind.file + _NEW)
            if not new:
                raise KeyProblem(sentence(TextKey.ERROR_NO_NEW_KEY))
            row = self._row(id)
            (self._folder / (kind.file + _NEW)).replace(self._folder / kind.file)
            made = row["new_made"] if row else None
            self._set(id, added=self._clock().isoformat(), made=made, new_made=None, worked=None)
            self._tried.pop(id, None)
        return self.get(id)

    def drop_new(self, id: str) -> Key:
        with self._lock:
            (self._folder / (self._kinds[id].file + _NEW)).unlink(missing_ok=True)
            self._set(id, new_made=None)
            self._tried.pop(id, None)
        return self.get(id)

    def remove(self, id: str) -> Key:
        """Delete the key, and a new one that waits. The user does not want it, so no notice asks for it."""
        with self._lock:
            for end in ("", _NEW):
                (self._folder / (self._kinds[id].file + end)).unlink(missing_ok=True)
            self._set(id, added=None, made=None, worked=None, new_made=None, is_hidden=1)
            self._tried.pop(id, None)
        return self.get(id)

    def set_made(self, id: str, made: date) -> Key:
        if made > self._today():
            raise KeyProblem(sentence(TextKey.ERROR_KEY_FUTURE))
        self._set(self._kinds[id].id, made=made.isoformat())
        return self.get(id)

    def hide(self, id: str) -> Key:
        """Show no notice while this key is missing."""
        self._set(self._kinds[id].id, is_hidden=1)
        return self.get(id)

    def _today(self) -> date:
        return self._clock().astimezone().date()

    def _read(self, name: str) -> str | None:
        try:
            return (self._folder / name).read_text(encoding="utf-8").strip() or None
        except FileNotFoundError:
            return None

    def _write(self, name: str, key: str) -> None:
        """Only this user can read the file, from its first moment."""
        self._folder.mkdir(parents=True, exist_ok=True)
        half = self._folder / f"{name}.half"
        half.unlink(missing_ok=True)
        with os.fdopen(os.open(half, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as file:
            file.write(key)
        half.replace(self._folder / name)

    def _note_use(self, id: str) -> None:
        """Store that it works, but not each time: a change of the database makes the page think again."""
        last = _moment(self._row(id), "worked")
        if last is None or self._clock() - last >= _NOTE_USE_EVERY:
            self._set(id, worked=self._clock().isoformat())

    def _row(self, id: str) -> sqlite3.Row | None:
        with self._database.connect() as db:
            row: sqlite3.Row | None = db.execute(
                "SELECT * FROM keys WHERE id = ?", (self._rows + id,)
            ).fetchone()
        return row

    def _set(self, id: str, **values: str | int | None) -> None:
        with self._database.connect() as db:
            db.execute("INSERT INTO keys (id) VALUES (?) ON CONFLICT DO NOTHING", (self._rows + id,))
            columns = ", ".join(f"{name} = ?" for name in values)
            db.execute(f"UPDATE keys SET {columns} WHERE id = ?", (*values.values(), self._rows + id))


def _tail(key: str | None) -> str | None:
    return key[-_SHOWN:] if key and len(key) >= _LEAST_TO_SHOW else None


def _text(day: date | None) -> str | None:
    return day.isoformat() if day else None


def _moment(row: sqlite3.Row | None, name: str) -> datetime | None:
    return datetime.fromisoformat(row[name]) if row and row[name] else None


def _end(kind: KeyKind, made: date | None, worked: datetime | None) -> date | None:
    """The day when it ends, by its age or because nobody uses it. The first one counts."""
    ends = []
    if kind.lasts_years and made:
        ends.append(_later(made, 12 * kind.lasts_years))
    if kind.lasts_days and made:
        ends.append(made + timedelta(days=kind.lasts_days))
    if kind.unused_months and worked:
        ends.append(_later(worked.astimezone().date(), kind.unused_months))
    return min(ends, default=None)


def _warn_before(kind: KeyKind) -> timedelta:
    """How long before the end the page warns. For a short life, the second half."""
    life = timedelta(days=(kind.lasts_years or 0) * 365 + (kind.lasts_days or 0))
    return min(_WARN_BEFORE, life / 2) if life else _WARN_BEFORE


def _later(day: date, months: int) -> date:
    years, month = divmod(day.month - 1 + months, 12)
    for last in (day.day, 30, 29, 28):
        try:
            return date(day.year + years, month + 1, min(day.day, last))
        except ValueError:  # The month is shorter.
            continue
    raise AssertionError("each month has 28 days")
