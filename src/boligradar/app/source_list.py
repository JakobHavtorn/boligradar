"""The sources that this version can read."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import NamedTuple

from boligradar.app.settings import Settings
from boligradar.sources.base import ListingIndex, PageReader
from boligradar.sources.danbolig import Danbolig
from boligradar.sources.edc import Edc
from boligradar.sources.estate import Estate
from boligradar.sources.home import HomeAgent
from boligradar.sources.lokalbolig import LokalBolig
from boligradar.sources.nybolig import Nybolig


class Sources(NamedTuple):
    """How to make the adapters, by source name. A round makes new ones, to read robots.txt again.

    An index that also reads pages is in `indexes` only.
    """

    indexes: Mapping[str, Callable[[], ListingIndex]]
    readers: Mapping[str, Callable[[], PageReader]] = {}  # the sources that read pages, and find no homes


_ALL = Sources(
    indexes={Danbolig.name: Danbolig, HomeAgent.name: HomeAgent},
    readers={Nybolig.name: Nybolig, Estate.name: Estate, Edc.name: Edc, LokalBolig.name: LokalBolig},
)


def enabled_sources(settings: Settings) -> Sources:
    unknown = settings.sources.keys() - _ALL.indexes.keys() - _ALL.readers.keys()
    if unknown:
        raise ValueError(f"settings.toml names unknown sources: {', '.join(sorted(unknown))}")
    return Sources(
        {name: create for name, create in _ALL.indexes.items() if settings.is_enabled(name)},
        {name: create for name, create in _ALL.readers.items() if settings.is_enabled(name)},
    )
