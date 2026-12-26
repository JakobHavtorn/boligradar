"""Reads a source for one area, and stores what it finds."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import NamedTuple

from boligradar.app.database import Database
from boligradar.app.home_store import HomeStore, now
from boligradar.app.run_store import RunStore
from boligradar.model import Area, HomeType, ListingRef
from boligradar.sources.base import ListingSource, SourceBlocked, SourceError

HOME_TYPES = {HomeType.HOUSE, HomeType.TERRACED_HOUSE}
_PAGES_THAT_MAY_FAIL_IN_A_ROW = 3


class Progress(NamedTuple):
    """How far a run is. `pages` is None until the result list is complete."""

    found: int
    pages_read: int = 0
    pages: int | None = None


class Outcome(NamedTuple):
    found: int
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
        for ref in source.search(area, HOME_TYPES):
            homes.save_ref(ref, area, started, is_first_run=is_first_run)
            refs[ref.external_id] = ref
            report(Progress(len(refs)))
        found = len(refs)
        warning = _read_pages(source, homes, list(refs.values()), started, report)
        if before is not None and _is_far_fewer(found, before):
            gone = 0
            warning = (
                f"{source.name} showed {found} homes in {area}, and {before} last time. "
                "No home is marked as gone, unless the next run shows the same."
            )
        else:
            gone = homes.mark_gone(source.name, area, set(refs), started)
    except BaseException as error:
        runs.finish(run_id, clock(), found, str(error) or type(error).__name__, complete=False)
        raise
    runs.finish(run_id, clock(), found, warning, complete=True)
    return Outcome(found, gone, warning)


def _read_pages(
    source: ListingSource,
    homes: HomeStore,
    refs: list[ListingRef],
    at: datetime,
    report: Callable[[Progress], None],
) -> str | None:
    """Read the pages of new and changed listings. A bad page gives a warning, three in a row stop the run."""
    waiting = homes.without_details(refs)
    failures: list[tuple[ListingRef, SourceError]] = []
    in_a_row = 0
    report(Progress(len(refs), 0, len(waiting)))
    for number, ref in enumerate(waiting, start=1):
        try:
            homes.save_details(ref, source.fetch(ref), at)
            in_a_row = 0
        except SourceBlocked:
            raise
        except SourceError as error:
            failures.append((ref, error))
            in_a_row += 1
            if in_a_row == _PAGES_THAT_MAY_FAIL_IN_A_ROW:
                raise
        report(Progress(len(refs), number, len(waiting)))
    if not failures:
        return None
    streets = ", ".join(ref.address.street for ref, _ in failures)
    return (
        f"All {len(refs)} homes are in the list, but {len(failures)} may lack details, "
        f"because their own page could not be read: {streets}. The first error: {failures[0][1]}"
    )


def _is_far_fewer(found: int, before: int) -> bool:
    """Whether the drop looks like a fault. A few homes less in a small area is normal."""
    return found < before / 2 and before - found >= 5
