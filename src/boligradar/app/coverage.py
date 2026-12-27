"""Counts what each index shows in the regions of a search, so that a missing home is not taken for none."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

from pydantic import BaseModel

from boligradar.app.run_store import RunResult
from boligradar.model import Area, Home, Status
from boligradar.search.search import Region, Search


class IndexCoverage(BaseModel):
    source: str
    homes: int
    only_here: int  # homes that no other index shows
    is_complete: bool  # whether the last run was complete in each area of the region


class RegionCoverage(BaseModel):
    region: str
    homes: int  # homes for sale that any index shows
    indexes: list[IndexCoverage]


def coverage(
    search: Search,
    homes: Iterable[Home],
    indexes: Sequence[str],  # those that are switched on
    results: Mapping[tuple[str, Area], RunResult],
) -> list[RegionCoverage]:
    """The homes for sale in each region, before the limits of the search."""
    for_sale = [home for home in homes if home.status is Status.FOR_SALE]
    return [_of_region(region, for_sale, indexes, results) for region in search.regions]


def _of_region(
    region: Region,
    homes: Sequence[Home],
    indexes: Sequence[str],
    results: Mapping[tuple[str, Area], RunResult],
) -> RegionCoverage:
    shown_by = [home.shown_by & set(indexes) for home in homes if region.contains(home)]

    def is_complete(source: str) -> bool:
        found = [results.get((source, area)) for area in region.areas]
        return all(result is not None and result.complete for result in found)

    return RegionCoverage(
        region=region.name,
        homes=sum(bool(sources) for sources in shown_by),
        indexes=[
            IndexCoverage(
                source=source,
                homes=sum(source in sources for sources in shown_by),
                only_here=sum(sources == {source} for sources in shown_by),
                is_complete=is_complete(source),
            )
            for source in indexes
        ],
    )
