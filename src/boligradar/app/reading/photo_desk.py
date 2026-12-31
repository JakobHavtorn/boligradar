"""Looks at the photos of a home with the model, for the facts that no text states."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timedelta
from typing import NamedTuple

from boligradar.app.storage.home_store import now
from boligradar.app.storage.photo_files import MEDIA_TYPE, PhotoFiles
from boligradar.app.storage.photo_store import PhotoStore
from boligradar.extraction.harness import Picture, Question, Reply
from boligradar.extraction.photos import Known, ShownPhoto, choose, look_at_photos
from boligradar.facts import FactType, photo_facts
from boligradar.model import Home, Listing, Photo, PhotoFacts, Seen

_KEPT_FOR = timedelta(days=30)  # after a home has gone


class Unseen(NamedTuple):
    """The photos of a home that a model can still learn from."""

    listing: Listing
    photos: list[Photo]
    facts: dict[str, FactType]  # those that no text states, and that a photo can show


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

    def unseen(
        self, homes: Iterable[Home], facts: Mapping[str, FactType], *, again: bool = False
    ) -> dict[int, Unseen]:
        """The homes whose photos a model has not looked at as they are now, for what we want to know now.

        With `again`, a look that has all of that does not count.
        """
        if not self.limit:
            return {}
        homes = list(homes)
        listing_ids = [listing.id for home in homes for listing in home.listings]
        photos, looks = self.store.of_listings(listing_ids), self.store.last_looks(listing_ids)
        found = {}
        for home in homes:
            listing = next((one for one in home.ranked if one.id in photos), None)
            missing = _missing(home, facts)
            if listing is None or not missing or self._must_wait(photos[listing.id]):
                continue
            look = looks.get(listing.id)
            is_done = (
                not again
                and look is not None
                and look.is_from_this_version
                and not look.found.missed
                and set(look.offered) == {one.url for one in photos[listing.id]}
                and missing.keys() <= set(look.found.asked)
            )
            if not is_done:
                found[home.id] = Unseen(listing, photos[listing.id], missing)
        return found

    def _must_wait(self, photos: list[Photo]) -> bool:
        return any(self.files.must_wait(photo.url) for photo in photos)

    def _has_seen(self, listing: Listing, photos: list[Photo], facts: Mapping[str, FactType]) -> bool:
        """Whether the last look had all these photos and facts, so that another one teaches nothing."""
        last = self.store.last_looks([listing.id]).get(listing.id)
        return (
            last is not None
            and last.is_from_this_version
            and {photo.url for photo in photos} <= set(last.shown)
            and facts.keys() <= set(last.found.asked)
        )

    def look(
        self, unseen: Unseen, known: Known, ask: Callable[[Question], Reply], check: Callable[[], None]
    ) -> None:
        """Get the best photos, ask the model, and store what it saw. `check` can stop it with an error.

        Raises PhotosUnavailable, and what `ask` and `check` raise.
        """
        models: list[str] = []

        def ask_and_note(question: Question) -> Reply:
            reply = ask(question)
            models.append(reply.model)
            return reply

        listing, photos, facts = unseen
        sights = {key: fact.in_photos for key, fact in facts.items() if fact.in_photos}
        got = self.files.get(choose(photos, sights, self.limit), check)
        shown = [ShownPhoto(photo, Picture(data, MEDIA_TYPE)) for photo, data in got.photos]
        if got.missed and self._has_seen(listing, [one.photo for one in shown], facts):
            return
        seen = look_at_photos(shown, known, facts, ask_and_note)
        found = PhotoFacts(
            facts={
                key: Seen(value=one.value, photo=one.photo.url, confidence=one.confidence, quote=one.quote)
                for key, one in seen.items()
            },
            asked=tuple(facts),
            missed=tuple(photo.url for photo in got.missed),
        )
        self.store.add(listing.id, photos, [one.photo for one in shown], models[-1], found, self._clock())

    def tidy(self) -> None:
        """Delete the files of homes that have been gone for a while."""
        self.files.keep_only(self.store.wanted_since(self._clock() - _KEPT_FOR))


def _missing(home: Home, facts: Mapping[str, FactType]) -> dict[str, FactType]:
    """The facts that a photo can show and that no field, no text and no user states."""
    stated = {key for key, fact in home.facts.items() if fact.photo is None} | home.corrections.keys()
    if home.fields.covered_parking:
        stated.add("has_covered_parking")
    return {key: facts[key] for key in photo_facts(home.home_type, facts) if key not in stated}
