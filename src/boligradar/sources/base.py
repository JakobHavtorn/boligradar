"""What every listing source offers, and how it fails."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from typing import NamedTuple, Protocol

from boligradar.model import Area, HomeType, ListingDetails, ListingRef, UnreadableEntry


class TermsCheck(NamedTuple):
    """What we found when we looked for the source's terms."""

    checked: date
    result: str


class ListingSource(Protocol):
    name: str
    terms: TermsCheck
    # Raise it when the reader learns to read a changed page. Then pages with problems are read once more.
    reader_version: int

    def search(self, area: Area, home_types: set[HomeType]) -> Iterator[ListingRef | UnreadableEntry]:
        """All homes of these types in the area, one page of results at a time."""
        ...

    def fetch(self, ref: ListingRef) -> ListingDetails:
        """The details of one of the source's own listings. A changed part of the page is a problem in them.

        Raises `WrongPage` when the page is not the page of this listing.
        """
        ...


class SourceError(Exception):
    """The source gave no usable answer. It never means "no homes"."""


class SourceBlocked(SourceError):
    """The source refuses us: 403, 429, a bot check or robots.txt. Do not work around it."""


class SourceUnavailable(SourceError):
    """The source did not answer, or answered with an error."""


class WrongPage(SourceError):
    """The page is not a listing page, or it shows another home."""


class PageChanged(SourceError):
    """The answer no longer looks as expected."""

    def __init__(self, page: str, missing: str) -> None:
        super().__init__(f"{page} no longer looks as expected: {missing} is missing")
        self.missing = missing
