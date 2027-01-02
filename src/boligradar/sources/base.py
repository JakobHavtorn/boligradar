"""What every listing source offers, and how it fails."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from typing import NamedTuple, Protocol, runtime_checkable

from boligradar.model import (
    Address,
    Area,
    HomeType,
    ListingDetails,
    ListingRef,
    ShopFacts,
    UnreadableEntry,
)


class TermsCheck(NamedTuple):
    """What we found when we looked for the source's terms."""

    checked: date
    result: str


class Source(Protocol):
    """A website of an estate agent. It finds homes, reads pages, or does both."""

    name: str
    terms: TermsCheck


@runtime_checkable
class ListingIndex(Source, Protocol):
    """Finds homes, also those that other agents sell."""

    def search(self, area: Area, home_types: set[HomeType]) -> Iterator[ListingRef | UnreadableEntry]:
        """All homes of these types in the area, one page of results at a time."""
        ...


@runtime_checkable
class PageReader(Source, Protocol):
    """Reads the pages of the homes that this agent sells, whichever index found them."""

    # Raise it when the reader learns to read a changed page. Then pages with problems are read once more.
    reader_version: int

    def read(self, ref: ListingRef) -> ListingDetails | None:
        """The details of a home whose `seller_listing` is at this source.

        Returns None when the site has no page for it. A changed part of the page is a problem in the
        details. Raises `WrongPage` when the page is not the page of this home.
        """
        ...


@runtime_checkable
class AddressFinder(PageReader, Protocol):
    """A reader whose site lists its homes by address, so that we can find one without its number."""

    def cases_at(self, address: Address) -> list[str]:
        """The agent's own numbers of the listings at this address. Some can be old."""
        ...


@runtime_checkable
class ShopReader(PageReader, Protocol):
    """A reader whose site has a page for each shop, with the address of the shop."""

    def read_shop(self, link: str) -> ShopFacts:
        """What the page of a shop states: its name and its own general address.

        The page is the one that a listing links. Raises the errors of `read`; a changed part of the page
        is `PageChanged`, not a missing shop.
        """
        ...


class SourceError(Exception):
    """The source gave no usable answer. It never means "no homes"."""


class SourceBlocked(SourceError):
    """The source refuses us: 403, 429, a bot check or robots.txt. Do not work around it."""


class SourceUnavailable(SourceError):
    """The source did not answer, or answered with an error."""


class PageMissing(SourceUnavailable):
    """The source has no such page: 404."""


class FileRefused(SourceUnavailable):
    """The answer is no file that we take: it is too large, a page, or on another site."""


class AreaNotCovered(SourceError):
    """We cannot ask the source for this area. It can still have homes there, and other areas still work."""


class WrongPage(SourceError):
    """The page is not a listing page, or it shows another home."""


class PageChanged(SourceError):
    """The answer no longer looks as expected."""

    def __init__(self, page: str, missing: str) -> None:
        super().__init__(f"{page} no longer looks as expected: {missing} is missing")
        self.missing = missing
