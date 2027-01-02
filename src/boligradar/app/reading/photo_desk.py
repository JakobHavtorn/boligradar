"""The photos of a home that a model reads, and the files behind them."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime, timedelta

from boligradar.app.storage.home_store import now
from boligradar.app.storage.photo_files import MEDIA_TYPE, PhotoFiles
from boligradar.app.storage.photo_store import PhotoStore
from boligradar.extraction.harness import Picture
from boligradar.extraction.photos import ShownPhoto, choose
from boligradar.facts import Sight
from boligradar.model import Home, Listing, Photo

_KEPT_FOR = timedelta(days=30)  # after a home has gone


class PhotoDesk:
    def __init__(
        self,
        store: PhotoStore,
        files: PhotoFiles,
        limit: int,  # photos for each home. 0 means none.
        clock: Callable[[], datetime] = now,
    ) -> None:
        self.store = store
        self.files = files
        self.limit = limit
        self._clock = clock

    def of_home(self, home: Home) -> tuple[Listing | None, list[Photo]]:
        """The first listing in the order that counts that has photos, with its photos."""
        photos = self.store.of_listings(one.id for one in home.ranked)
        listing = next((one for one in home.ranked if one.id in photos), None)
        return listing, photos.get(listing.id, []) if listing else []

    def shown(
        self, photos: list[Photo], sights: Mapping[str, Sight], check: Callable[[], None]
    ) -> tuple[list[ShownPhoto], list[Photo]]:
        """The best photos as pictures for the model, and those that we could not get.

        `check` can stop the fetching with an error. Raises PhotosUnavailable when there are photos but we
        could get none of them.
        """
        if not photos or not self.limit:
            return [], []
        got = self.files.get(choose(photos, sights, self.limit), check)
        shown = [ShownPhoto(photo, Picture(data, MEDIA_TYPE)) for photo, data in got.photos]
        return shown, list(got.missed)

    def tidy(self) -> None:
        """Delete the files of homes that have been gone for a while."""
        self.files.keep_only(self.store.wanted_since(self._clock() - _KEPT_FOR))
