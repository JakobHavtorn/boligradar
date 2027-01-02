"""Keeps small copies of the photos that a model reads, on this computer only.

The server and the tools of a model are programs of their own, and both get photos. So each site serves
one home at a time, also between two programs, and a site that refused one of them has refused both.
"""

from __future__ import annotations

import hashlib
import io
import sqlite3
import threading
from collections.abc import Callable, Collection, Iterator, Sequence
from contextlib import closing, contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import NamedTuple, Protocol
from urllib.parse import urlsplit

from PIL import Image, UnidentifiedImageError

from boligradar.app.storage.home_store import now
from boligradar.model import Photo, Sentence, TextKey, in_english, sentence
from boligradar.sources.base import PageMissing, SourceBlocked, SourceError

PHOTOS_FOLDER = "photos"
MEDIA_TYPE = "image/jpeg"
_LONGEST_SIDE = 1024
_LONGEST_SIDE_OF_PLAN = 1536  # The words in a plan are small.
_WAIT = timedelta(days=1)  # until we ask again for what a site did not give
_SHARED = "waits.sqlite3"
_TURNS = "turns"  # one lock file per site, so that only one program serves a site at a time
_TURN = 120  # seconds that a program waits until another one has its photos
_LONG_AGO = datetime.min.replace(tzinfo=UTC)
_UNREADABLE = (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError)


class PhotoClient(Protocol):
    """Gets files from one site, by the rules for collecting."""

    def download(self, path: str) -> bytes: ...


class PhotosUnavailable(Exception):
    """We could get none of the photos. `why` is a sentence for the user."""

    def __init__(self, why: Sentence) -> None:
        super().__init__(in_english(why))
        self.why = why


class StoredPhoto(NamedTuple):
    photo: Photo
    data: bytes


class Got(NamedTuple):
    photos: list[StoredPhoto]
    missed: list[Photo]  # those that the site can give later, after a timeout or a refusal


class PhotoFiles:
    """The photos behind one folder, from the sites of the agents.

    Each site keeps its polite client and serves one home at a time: one request after the other, with
    the pause, so several homes can download their photos at the same time when they come from several
    sites.
    """

    def __init__(
        self,
        folder: Path,
        create_client: Callable[[str], PhotoClient],
        clock: Callable[[], datetime] = now,
    ) -> None:
        self._folder = folder
        self._create_client = create_client
        self._clock = clock
        self._waits: dict[str, datetime] = {}  # until when we do not ask for a site or for one photo
        self._clients: dict[str, tuple[date, PhotoClient]] = {}  # the client of each site, kept for a day
        self._queues: dict[str, threading.Lock] = {}  # the turn of each site, one home at a time
        self._guard = threading.Lock()  # the dictionaries above

    @staticmethod
    def name(url: str) -> str:
        """The name of the file with the photo from this address."""
        return f"{hashlib.sha256(url.encode()).hexdigest()[:32]}.jpg"

    def path_of(self, url: str) -> str | None:
        """Where the page finds the photo from this address, if we have it."""
        name = self.name(url)
        return f"/api/photos/{name}" if self.find(name) else None

    def paths_of(self, urls: Collection[str]) -> dict[str, str]:
        """Where the page finds each of these photos. Photos that we lack are left out."""
        files = {one.name for one in self._files()}
        return {url: f"/api/photos/{name}" for url in urls if (name := self.name(url)) in files}

    def find(self, name: str) -> Path | None:
        """The file with this name, if we have it. The name can come from anywhere."""
        return next((one for one in self._files() if one.name == name), None)

    def must_wait(self, url: str) -> bool:
        """Whether this photo failed in the last day, or its site refused us."""
        return any(self._waits.get(key, self._clock()) > self._clock() for key in (url, _site(url)))

    def get(self, photos: Sequence[Photo], check: Callable[[], None]) -> Got:
        """The photos that we have or can get, one home at a time per site. `check` can stop it with an
        error.

        Each site holds its turn while this home's photos download, so a site never serves two homes at
        once. Raises PhotosUnavailable when there are none.
        """
        if all((self._folder / self.name(photo.url)).exists() for photo in photos):
            return self._get(photos, check)
        self._folder.mkdir(parents=True, exist_ok=True)
        self._read_waits()
        with self._turns_of(photos):
            try:
                return self._get(photos, check)
            finally:
                self._write_waits()

    def _get(self, photos: Sequence[Photo], check: Callable[[], None]) -> Got:
        found: list[StoredPhoto] = []
        missed: list[Photo] = []
        problem = ""
        for photo in photos:
            check()
            file, site = self._folder / self.name(photo.url), _site(photo.url)
            if not file.exists():
                if self.must_wait(site):
                    problem = problem or f"{site} refused us today"
                    missed.append(photo)
                    continue
                try:
                    data = _made_smaller(
                        self._client_of(site).download(photo.url), is_plan=photo.is_floor_plan
                    )
                except SourceBlocked as error:
                    self._waits[site] = self._clock() + _WAIT
                    with self._guard:
                        self._clients.pop(site, None)  # The next day starts with a new client.
                    problem = str(error)
                    missed.append(photo)
                    continue
                except PageMissing as error:
                    problem = str(error)
                    continue
                except SourceError as error:
                    problem = str(error)
                    missed.append(photo)
                    continue
                except _UNREADABLE:
                    problem = f"a file from {site} is not a picture that we can read"
                    continue
                unfinished = file.with_suffix(".part")
                unfinished.write_bytes(data)
                unfinished.replace(file)
            found.append(StoredPhoto(photo, file.read_bytes()))
        if not found:
            raise PhotosUnavailable(sentence(TextKey.ERROR_PHOTOS_PROBLEM, str(problem)))
        self._waits.update({photo.url: self._clock() + _WAIT for photo in missed})
        return Got(found, missed)

    def _client_of(self, site: str) -> PhotoClient:
        """The client of one site, kept for the day, so that its pause and its refusals hold for every
        home.

        A new day brings a new client, which reads robots.txt again.
        """
        with self._guard:
            made, client = self._clients.get(site, (None, None))
            today = self._clock().date()
            if client is None or made != today:
                client = self._create_client(site)
                self._clients[site] = (today, client)
            return client

    def _queue_of(self, site: str) -> threading.Lock:
        """The queue of one site: its homes' photos download one after the other, in turn."""
        with self._guard:
            return self._queues.setdefault(site, threading.Lock())

    @contextmanager
    def _turns_of(self, photos: Sequence[Photo]) -> Iterator[None]:
        """The turn of every site behind these photos, taken in one order so that turns never wait on
        each other.

        Each site serves one home at a time: a second home of the same site waits here, and a program of
        its own waits in the lock file. Two homes of two sites download at the same time.
        """
        sites = sorted({_site(photo.url) for photo in photos})
        queues = [self._queue_of(site) for site in sites]
        for queue in queues:
            queue.acquire()
        turns: list[sqlite3.Connection] = []
        try:
            for site in sites:
                turn = sqlite3.connect(self._turn_file(site), timeout=_TURN, isolation_level=None)
                try:
                    turn.execute("BEGIN EXCLUSIVE")
                except sqlite3.OperationalError as error:
                    turn.close()
                    raise PhotosUnavailable(sentence(TextKey.ERROR_PHOTOS_OTHER)) from error
                turns.append(turn)
            yield
        finally:
            for turn in turns:
                turn.close()
            for queue in queues:
                queue.release()

    def _turn_file(self, site: str) -> Path:
        file = self._folder / _TURNS / f"{hashlib.sha256(site.encode()).hexdigest()[:16]}.lock"
        file.parent.mkdir(parents=True, exist_ok=True)
        return file

    def _read_waits(self) -> None:
        """Take what other programs learned about sites and photos that wait."""
        with closing(sqlite3.connect(self._folder / _SHARED, timeout=_TURN, isolation_level=None)) as shared:
            shared.execute("CREATE TABLE IF NOT EXISTS waits (key TEXT PRIMARY KEY, until TEXT NOT NULL)")
            for key, until in shared.execute("SELECT key, until FROM waits"):
                self._waits[key] = max(datetime.fromisoformat(until), self._waits.get(key, _LONG_AGO))

    def _write_waits(self) -> None:
        """Share what we learned, and keep what another program learned meanwhile."""
        waits = {key: one for key, one in self._waits.items() if one > self._clock()}
        with closing(sqlite3.connect(self._folder / _SHARED, timeout=_TURN, isolation_level=None)) as shared:
            try:
                shared.execute("BEGIN IMMEDIATE")
            except sqlite3.OperationalError:
                # Another program shares its waits; ours count for this program until it can share them.
                return
            shared.execute("CREATE TABLE IF NOT EXISTS waits (key TEXT PRIMARY KEY, until TEXT NOT NULL)")
            for key, until in shared.execute("SELECT key, until FROM waits"):
                waits[key] = max(datetime.fromisoformat(until), waits.get(key, _LONG_AGO))
            shared.execute("DELETE FROM waits")
            shared.executemany(
                "INSERT INTO waits VALUES (?, ?)", [(key, one.isoformat()) for key, one in waits.items()]
            )
            shared.execute("COMMIT")

    def keep_only(self, urls: Collection[str]) -> None:
        """Delete the files of all other photos."""
        names = {self.name(url) for url in urls}
        for file in self._files():
            if file.name not in names:
                file.unlink(missing_ok=True)

    def _files(self) -> Iterator[Path]:
        return self._folder.glob("*.jpg")


def _site(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


def _made_smaller(data: bytes, *, is_plan: bool) -> bytes:
    """A small JPEG without the notes that a camera adds, such as the place."""
    side = _LONGEST_SIDE_OF_PLAN if is_plan else _LONGEST_SIDE
    with Image.open(io.BytesIO(data)) as source:
        if source.mode in ("RGBA", "LA", "P"):  # A plan can be black on nothing.
            coloured = source.convert("RGBA")
            picture = Image.new("RGB", source.size, "white")
            picture.paste(coloured, mask=coloured.getchannel("A"))
        else:
            picture = source.convert("RGB")
    picture.thumbnail((side, side))
    small = io.BytesIO()
    picture.save(small, "JPEG", quality=82)
    return small.getvalue()
