"""The sources that this version can read."""

from __future__ import annotations

from collections.abc import Callable, Mapping

from boligradar.app.settings import Settings
from boligradar.sources.base import ListingSource
from boligradar.sources.danbolig import Danbolig

Sources = Mapping[str, Callable[[], ListingSource]]
"""How to make an adapter, by source name. A round of collecting makes new ones, to read robots.txt again."""

_SOURCES: Sources = {Danbolig.name: Danbolig}


def enabled_sources(settings: Settings) -> Sources:
    unknown = settings.sources.keys() - _SOURCES.keys()
    if unknown:
        raise ValueError(f"settings.toml names unknown sources: {', '.join(sorted(unknown))}")
    return {name: create for name, create in _SOURCES.items() if settings.is_enabled(name)}
