"""The sources that this version can read."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import NamedTuple

from boligradar.app.storage.settings import Settings
from boligradar.sources import local_plans
from boligradar.sources.all_sources import INDEXES, READERS
from boligradar.sources.base import ListingIndex, PageReader


class Sources(NamedTuple):
    """How to make the adapters, by source name. A round makes new ones, to read robots.txt again.

    An index that also reads pages is in `indexes` only.
    """

    indexes: Mapping[str, Callable[[], ListingIndex]]
    readers: Mapping[str, Callable[[], PageReader]] = {}  # the sources that read pages, and find no homes


def enabled_sources(settings: Settings) -> Sources:
    unknown = settings.sources.keys() - INDEXES.keys() - READERS.keys() - {local_plans.NAME}
    if unknown:
        raise ValueError(f"settings.toml names unknown sources: {', '.join(sorted(unknown))}")
    return Sources(
        {name: create for name, create in INDEXES.items() if settings.is_enabled(name)},
        {name: create for name, create in READERS.items() if settings.is_enabled(name)},
    )
