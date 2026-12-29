"""Keeps small copies of the photos that a model reads, on this computer only."""

from __future__ import annotations

import hashlib
import io
from collections.abc import Callable, Collection, Iterator, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import NamedTuple, Protocol
from urllib.parse import urlsplit

from PIL import Image, UnidentifiedImageError

from boligradar.app.home_store import now
from boligradar.model import Photo
from boligradar.sources.base import PageMissing, SourceBlocked, SourceError

PHOTOS_FOLDER = "photos"
MEDIA_TYPE = "image/jpeg"
_LONGEST_SIDE = 1024
_LONGEST_SIDE_OF_PLAN = 1536  # The words in a plan are small.
_WAIT = timedelta(days=1)  # until we ask again for what a site did not give
_UNREADABLE = (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError)


class PhotoClient(Protocol):
    """Gets files from one site, by the rules for collecting."""

    def download(self, path: str) -> bytes: ...


class PhotosUnavailable(Exception):
    """We could get none of the photos. The text is a sentence for the user."""


class StoredPhoto(NamedTuple):
    photo: Photo
    data: bytes


class Got(NamedTuple):
    photos: list[StoredPhoto]
    missed: list[Photo]  # those that the site can give later, after a timeout or a refusal


class PhotoFiles:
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

    @staticmethod
    def name(url: str) -> str:
        """The name of the file with the photo from this address."""
        return f"{hashlib.sha256(url.encode()).hexdigest()[:32]}.jpg"

    def path_of(self, url: str) -> str | None:
        """Where the page finds the photo from this address, if we have it."""
        name = self.name(url)
        return f"/api/photos/{name}" if self.find(name) else None

    def find(self, name: str) -> Path | None:
        """The file with this name, if we have it. The name can come from anywhere."""
        return next((one for one in self._files() if one.name == name), None)

    def must_wait(self, url: str) -> bool:
        """Whether this photo failed in the last day, or its site refused us."""
        return any(self._waits.get(key, self._clock()) > self._clock() for key in (url, _site(url)))

    def get(self, photos: Sequence[Photo], check: Callable[[], None]) -> Got:
        """The photos that we have or can get, one at a time. `check` can stop it with an error.

        Raises PhotosUnavailable when there are none.
        """
        clients: dict[str, PhotoClient] = {}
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
                    client = clients.get(site) or clients.setdefault(site, self._create_client(site))
                    data = _made_smaller(client.download(photo.url), is_plan=photo.is_floor_plan)
                except SourceBlocked as error:
                    self._waits[site] = self._clock() + _WAIT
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
                self._folder.mkdir(parents=True, exist_ok=True)
                unfinished = file.with_suffix(".part")
                unfinished.write_bytes(data)
                unfinished.replace(file)
            found.append(StoredPhoto(photo, file.read_bytes()))
        if not found:
            raise PhotosUnavailable(f"We could not get the photos: {problem}.")
        self._waits.update({photo.url: self._clock() + _WAIT for photo in missed})
        return Got(found, missed)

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
