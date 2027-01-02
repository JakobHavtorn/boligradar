"""Reads the pages of the selling agents, whichever index found the homes."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime

from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.shop_store import ShopStore
from boligradar.model import ListingDetails, ListingId, ListingRef, Sentence, Status, TextKey, sentence
from boligradar.sources.base import (
    AddressFinder,
    PageMissing,
    PageReader,
    ShopReader,
    SourceBlocked,
    SourceError,
    WrongPage,
)

_PAGES_THAT_MAY_FAIL_IN_A_ROW = 3


class PageReading:
    """The readers of one round of collecting. A changed part of a page costs only its own facts."""

    def __init__(
        self,
        readers: Mapping[str, PageReader],
        stopped: dict[str, SourceError],
        shops: ShopStore | None = None,
    ) -> None:
        """`stopped` has the sources that failed, with the reason. They get no requests. This adds to it.

        `shops` stores the shops that the pages name. None only in tests that read no shop.
        """
        self._readers = readers
        self.stopped = stopped
        self._shops = shops

    def read(
        self,
        homes: HomeStore,
        refs: Sequence[ListingRef],
        at: datetime,
        report: Callable[[int, int], None],
    ) -> list[Sentence]:
        """Read the pages of new and changed homes, and return warnings.

        `report` gets the number of pages that are done, and the number of all pages.
        """
        refs, warnings = self._with_sellers(homes, refs, at)
        by_reader = {
            name: [ref for ref in refs if ref.seller_listing and ref.seller_listing.source == name]
            for name in self._readers
        }
        waiting = {
            name: homes.to_read(sold, self._readers[name].reader_version) for name, sold in by_reader.items()
        }
        pages, done = sum(len(some) for some in waiting.values()), 0
        report(done, pages)
        for name, reader in self._readers.items():

            def tell(read: int, done: int = done) -> None:
                report(done + read, pages)

            warnings += self._read_site(name, reader, homes, waiting[name], len(by_reader[name]), at, tell)
            done += len(waiting[name])
            report(done, pages)
        if parts := homes.changed_parts(refs):
            warnings.append(sentence(TextKey.RUN_CHANGED_PARTS, counted(parts)))
        return warnings

    def _with_sellers(
        self, homes: HomeStore, refs: Sequence[ListingRef], at: datetime
    ) -> tuple[list[ListingRef], list[Sentence]]:
        """Name the seller's listing of homes whose index does not tell it, and return warnings.

        It looks for the address on the sites of all agents that list their homes with an address.
        """
        failed_before = set(self.stopped)
        found = []
        for ref in refs:
            if ref.seller_listing is None and ref.status is Status.FOR_SALE:
                known = homes.with_known_seller(ref, self._readers.keys())
                ref = known or ref.model_copy(update={"seller_listing": self._find_seller(homes, ref, at)})
            found.append(ref)
        warnings = [
            sentence(TextKey.RUN_NOT_BY_ADDRESS, name, str(error))
            for name, error in self.stopped.items()
            if name not in failed_before
        ]
        return found, warnings

    def _find_seller(self, homes: HomeStore, ref: ListingRef, at: datetime) -> ListingId | None:
        """The listing at the address of this home that is the same offer. It stores the page too."""
        for name, reader in self._readers.items():
            if name in self.stopped or not isinstance(reader, AddressFinder):
                continue
            try:
                for case in reader.cases_at(ref.address):
                    seller = ListingId(source=name, external_id=case)
                    sold_there = ref.model_copy(update={"seller_listing": seller})
                    try:
                        details = reader.read(sold_there)
                    except (PageMissing, WrongPage):
                        continue
                    if details and _is_same_offer(ref, details):
                        homes.save_details(sold_there, details, reader.reader_version, at)
                        self._save_shop(sold_there.seller_listing, details, name, reader, at)
                        return seller
            except SourceError as error:
                self.stopped[name] = error
        return None

    def read_shops_due(self, at: datetime) -> None:
        """Read the pages of the shops that are due, once per round, also when no listing changed.

        A shop whose page cannot be read waits `FRESH_FOR` for the next try, like a page that states no
        address.
        """
        if self._shops is None:
            return
        for name, reader in self._readers.items():
            if name in self.stopped or not isinstance(reader, ShopReader):
                continue
            for stored in self._shops.due([name], at):
                try:
                    facts = reader.read_shop(stored.shop.link or "")
                except SourceBlocked as error:
                    self.stopped[name] = error
                    facts = None
                except SourceError:
                    facts = None
                self._shops.read_page(stored.id, facts, at)

    def _save_shop(
        self,
        listing: ListingId | None,
        details: ListingDetails,
        name: str,
        reader: PageReader,
        at: datetime,
    ) -> None:
        """Store the shop that the page names, and read the page of the shop when it is due.

        A part of the page that we could not read keeps the shop that the page named before, like any
        other fact. A page that fails to load counts as a read, so the next try comes after 90 days.
        """
        if self._shops is None or listing is None or "shop" in details.unreadable:
            return
        stored = self._shops.named_by(listing, details.shop, at)
        if stored is None or not isinstance(reader, ShopReader):
            return
        try:
            facts = reader.read_shop(stored.shop.link or "")
        except SourceBlocked as error:
            self.stopped[name] = error
            facts = None
        except SourceError:
            facts = None
        self._shops.read_page(stored.id, facts, at)

    def _read_site(
        self,
        name: str,
        reader: PageReader,
        homes: HomeStore,
        waiting: Sequence[ListingRef],
        sold: int,
        at: datetime,
        report: Callable[[int], None],
    ) -> list[Sentence]:
        """Read the pages of one site. A refusal, or three pages in a row that fail, stops the site."""
        failures: list[tuple[ListingRef, SourceError]] = []
        missing = in_a_row = read = 0
        for number, ref in enumerate(waiting, start=1):
            if name in self.stopped:
                break
            try:
                details = reader.read(ref)
            except SourceError as error:
                failures.append((ref, error))
                in_a_row += 1
                if isinstance(error, SourceBlocked) or in_a_row == _PAGES_THAT_MAY_FAIL_IN_A_ROW:
                    self.stopped[name] = error
            else:
                if details is None:
                    missing += 1
                else:
                    homes.save_details(ref, details, reader.reader_version, at)
                    self._save_shop(ref.seller_listing, details, name, reader, at)
                    in_a_row = 0
                    read += 1
            report(number)
        warnings = []
        if missing:
            warnings.append(sentence(TextKey.RUN_NO_PAGE, name, str(missing)))
        if waiting and name in self.stopped:
            left = len(waiting) - read - missing
            warnings.append(sentence(TextKey.RUN_NO_ANSWER, name, str(self.stopped[name]), str(left)))
        elif failures:
            streets = ", ".join(ref.address.street for ref, _ in failures)
            warnings.append(
                sentence(
                    TextKey.RUN_MAY_LACK,
                    str(len(failures)),
                    str(sold),
                    name,
                    streets,
                    str(failures[0][1]),
                )
            )
        return warnings


def _is_same_offer(ref: ListingRef, details: ListingDetails) -> bool:
    """Whether the page is the offer that the index shows. Some agents still list homes that they sold."""
    shown, stated = ref.fields, details.fields
    return (
        not details.is_sold
        and shown.price is not None
        and shown.living_area is not None
        and (shown.price, shown.living_area) == (stated.price, stated.living_area)
    )


def counted(numbers: Counter[str]) -> str:
    return ", ".join(f"{what} ({count_homes(number)})" for what, number in numbers.most_common())


def count_homes(number: int) -> str:
    """The English words of a count, inside the value of a warning. The page writes its own words."""
    return "1 home" if number == 1 else f"{number} homes"
