"""The sources that this version can read."""

from __future__ import annotations

from collections.abc import Callable

from boligradar.app.settings import Settings
from boligradar.sources.base import ListingSource
from boligradar.sources.danbolig import Danbolig

_SOURCES: dict[str, Callable[[], ListingSource]] = {Danbolig.name: Danbolig}


def enabled_sources(settings: Settings) -> list[ListingSource]:
    """A new adapter for each source that is on, so that each run reads robots.txt again."""
    unknown = settings.sources.keys() - _SOURCES.keys()
    if unknown:
        raise ValueError(f"settings.toml names unknown sources: {', '.join(sorted(unknown))}")
    return [create() for name, create in _SOURCES.items() if settings.is_enabled(name)]
