"""Collects the homes that one index shows in one area, with their details."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Collection
from datetime import datetime
from typing import NamedTuple

from boligradar.app.collecting.read_pages import PageReading
from boligradar.app.storage.database import Database
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.run_store import RunStore
from boligradar.model import (
    Area,
    HomeType,
    ListingRef,
    SourceWarning,
    TextKey,
    UnreadableEntry,
    WarningKind,
    sentence,
    unkeyed,
)
from boligradar.sources.base import AreaNotCovered, ListingIndex, SourceError


class Progress(NamedTuple):
    """How far a run is. `pages` is None until the result list is complete."""

    found: int
    pages_read: int = 0
    pages: int | None = None


class Outcome(NamedTuple):
    found: int  # how many homes the result list has, also those that we could not read
    gone: int  # how many homes no index shows any more
    warnings: tuple[SourceWarning, ...] = ()  # one per kind and site, so that the page can group them


def collect(
    index: ListingIndex,
    area: Area,
    home_types: frozenset[HomeType],
    database: Database,
    pages: PageReading,
    report: Callable[[Progress], None] = lambda _: None,
    clock: Callable[[], datetime] = now,
    switched_on: Collection[str] = (),
) -> Outcome:
    """Store the homes of these types for sale in the area.

    Raises `SourceError` when the index gives no usable answer. That includes its own pages. When the site of
    another agent fails, the run is complete, with a warning.
    Homes are stored as they arrive. Only a complete run can mark a home as gone, and only when no index in
    `switched_on` shows it.
    """
    homes, runs = HomeStore(database), RunStore(database)
    started = clock()
    before = runs.last_found(index.name, area, home_types)
    first_time = {one for one in home_types if runs.is_first_run(index.name, area, one)}
    run_id = runs.start(index.name, area, home_types, started)
    report(Progress(0))
    found: int | None = None
    try:
        refs: dict[str, ListingRef] = {}
        skipped: list[UnreadableEntry] = []
        for entry in index.search(area, set(home_types)):
            if isinstance(entry, UnreadableEntry):
                skipped.append(entry)
                continue
            homes.save_ref(entry, area, started, is_first_run=entry.home_type in first_time)
            refs[entry.external_id] = entry
            report(Progress(len(refs)))
        if skipped and not refs:
            raise SourceError(f"No home in {index.name}'s result list can be read: {skipped[0].reason}")
        found = len(refs) + len(skipped)
        warnings = _skipped(index.name, skipped)
        warnings += pages.read(
            homes, list(refs.values()), started, lambda read, all_: report(Progress(len(refs), read, all_))
        )
        if index.name in pages.stopped:
            raise pages.stopped[index.name]
        gone = 0
        if any(entry.external_id is None for entry in skipped):
            warnings.append(
                SourceWarning(
                    kind=WarningKind.UNREAD_LIST,
                    site=index.name,
                    note=sentence(TextKey.WARN_NOT_GONE),
                )
            )
        elif before is not None and _is_far_fewer(found, before):
            warnings.append(
                SourceWarning(
                    kind=WarningKind.FEWER_HOMES,
                    site=index.name,
                    note=sentence(TextKey.WARN_FEWER, index.name, str(found), str(before)),
                )
            )
        else:
            seen = {entry.external_id for entry in skipped if entry.external_id} | set(refs)
            gone = homes.mark_gone(index.name, area, home_types, seen, started, {index.name, *switched_on})
    except BaseException as error:
        messages = (unkeyed(str(error) or type(error).__name__),)
        covered = not isinstance(error, AreaNotCovered)
        runs.finish(run_id, clock(), found, messages, complete=False, covered=covered)
        raise
    runs.finish(run_id, clock(), found, tuple(warnings), complete=True)
    return Outcome(found, gone, tuple(warnings))


def _skipped(source: str, entries: list[UnreadableEntry]) -> list[SourceWarning]:
    """One warning per reason, with how many homes of the result list it hit."""
    counts = Counter(entry.reason for entry in entries)
    return [
        SourceWarning(
            kind=WarningKind.UNREAD_LIST,
            site=source,
            note=sentence(TextKey.WARN_UNREAD_LIST, source, str(count), reason),
        )
        for reason, count in counts.items()
    ]


def _is_far_fewer(found: int, before: int) -> bool:
    """Whether the drop looks like a fault. A few homes less in a small area is normal."""
    return found < before / 2 and before - found >= 5
