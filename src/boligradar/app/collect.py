"""Reads a source for one area, and stores what it finds."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from datetime import datetime
from typing import NamedTuple

from boligradar.app.database import Database
from boligradar.app.home_store import HomeStore, now
from boligradar.app.run_store import RunStore
from boligradar.model import Area, HomeType, ListingRef, UnreadableEntry
from boligradar.sources.base import ListingSource, SourceBlocked, SourceError

HOME_TYPES = {HomeType.HOUSE, HomeType.TERRACED_HOUSE}
_PAGES_THAT_MAY_FAIL_IN_A_ROW = 3


class Progress(NamedTuple):
    """How far a run is. `pages` is None until the result list is complete."""

    found: int
    pages_read: int = 0
    pages: int | None = None


class Outcome(NamedTuple):
    found: int  # how many homes the result list has, also those that we could not read
    gone: int
    warning: str | None = None


def collect(
    source: ListingSource,
    area: Area,
    database: Database,
    report: Callable[[Progress], None] = lambda _: None,
    clock: Callable[[], datetime] = now,
) -> Outcome:
    """Store the homes for sale in the area. Raises `SourceError` when the source gives no usable answer.

    Homes are stored as they arrive. Only a complete run can mark a home as gone.
    """
    homes, runs = HomeStore(database), RunStore(database)
    started = clock()
    before = runs.last_found(source.name, area)
    is_first_run = not runs.has_complete_run(source.name, area)
    run_id = runs.start(source.name, area, started)
    report(Progress(0))
    found: int | None = None
    try:
        refs: dict[str, ListingRef] = {}
        skipped: list[UnreadableEntry] = []
        for entry in source.search(area, HOME_TYPES):
            if isinstance(entry, UnreadableEntry):
                skipped.append(entry)
                continue
            homes.save_ref(entry, area, started, is_first_run=is_first_run)
            refs[entry.external_id] = entry
            report(Progress(len(refs)))
        if skipped and not refs:
            raise SourceError(f"No home in {source.name}'s result list can be read: {skipped[0].reason}")
        found = len(refs) + len(skipped)
        warnings = _skipped(skipped)
        warnings += _read_pages(source, homes, list(refs.values()), started, report)
        gone = 0
        if any(entry.external_id is None for entry in skipped):
            warnings.append(
                "No home is marked as gone, because we cannot tell which homes we could not read."
            )
        elif before is not None and _is_far_fewer(found, before):
            warnings.append(
                f"{source.name} showed {found} homes in {area}, and {before} last time. "
                "No home is marked as gone, unless the next run shows the same."
            )
        else:
            seen = {entry.external_id for entry in skipped if entry.external_id} | set(refs)
            gone = homes.mark_gone(source.name, area, seen, started)
        warning = " ".join(warnings) or None
    except BaseException as error:
        runs.finish(run_id, clock(), found, str(error) or type(error).__name__, complete=False)
        raise
    runs.finish(run_id, clock(), found, warning, complete=True)
    return Outcome(found, gone, warning)


def _skipped(entries: list[UnreadableEntry]) -> list[str]:
    if not entries:
        return []
    reasons = _counted(Counter(entry.reason for entry in entries))
    return [f"The result list has {_homes(len(entries))} that we could not read: {reasons}."]


def _counted(numbers: Counter[str]) -> str:
    return ", ".join(f"{what} ({_homes(number)})" for what, number in numbers.most_common())


def _homes(number: int) -> str:
    return "1 home" if number == 1 else f"{number} homes"


def _read_pages(
    source: ListingSource,
    homes: HomeStore,
    refs: list[ListingRef],
    at: datetime,
    report: Callable[[Progress], None],
) -> list[str]:
    """Read the pages of new and changed listings, and return warnings.

    A changed part of a page costs only its own facts. Three pages in a row that we must reject stop the run.
    """
    waiting = homes.to_read(refs, source.reader_version)
    failures: list[tuple[ListingRef, SourceError]] = []
    in_a_row = 0
    report(Progress(len(refs), 0, len(waiting)))
    for number, ref in enumerate(waiting, start=1):
        try:
            homes.save_details(ref, source.fetch(ref), source.reader_version, at)
            in_a_row = 0
        except SourceBlocked:
            raise
        except SourceError as error:
            failures.append((ref, error))
            in_a_row += 1
            if in_a_row == _PAGES_THAT_MAY_FAIL_IN_A_ROW:
                raise
        report(Progress(len(refs), number, len(waiting)))
    warnings = []
    if failures:
        streets = ", ".join(ref.address.street for ref, _ in failures)
        warnings.append(
            f"{len(failures)} of {_homes(len(refs))} may lack details, because their own page could not be "
            f"read: {streets}. The first error: {failures[0][1]}."
        )
    if parts := homes.changed_parts(refs):
        warnings.append(
            f"Parts of listing pages look changed, so their facts can be missing: {_counted(parts)}."
        )
    return warnings


def _is_far_fewer(found: int, before: int) -> bool:
    """Whether the drop looks like a fault. A few homes less in a small area is normal."""
    return found < before / 2 and before - found >= 5
