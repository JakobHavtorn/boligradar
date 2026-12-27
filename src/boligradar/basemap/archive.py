"""Reads tiles from the map file. The format is PMTiles: https://docs.protomaps.com/pmtiles/"""

from __future__ import annotations

import gzip
import json
import mmap
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from pmtiles.tile import Entry, deserialize_directory, deserialize_header, find_tile, zxy_to_tileid

# Where our own metadata names the build that the map was cut from.
BUILD = "boligradar:build"
_MOST_LEVELS = 4  # of directories inside directories


class MapInfo(NamedTuple):
    build: str  # the day of the map, such as "20261226"
    size: int  # bytes


class MapArchive:
    """An open map file. It stays readable when a newer file takes its place."""

    def __init__(self, file: Path) -> None:
        with file.open("rb") as opened:
            self._data = mmap.mmap(opened.fileno(), 0, access=mmap.ACCESS_READ)
        self._header = deserialize_header(self._data[:127])
        self._directory = lru_cache(maxsize=64)(self._read_directory)
        start = self._header["metadata_offset"]
        metadata = json.loads(gzip.decompress(self._data[start : start + self._header["metadata_length"]]))
        self.info = MapInfo(build=metadata[BUILD], size=len(self._data))

    def tile(self, zoom: int, x: int, y: int) -> bytes | None:
        """A compressed tile, or None when the map does not have it."""
        if not (0 <= zoom <= self._header["max_zoom"] and 0 <= x < 1 << zoom and 0 <= y < 1 << zoom):
            return None
        wanted = zxy_to_tileid(zoom, x, y)
        offset, length = self._header["root_offset"], self._header["root_length"]
        for _ in range(_MOST_LEVELS):
            entry = find_tile(self._directory(offset, length), wanted)
            if entry is None:
                return None
            if entry.run_length > 0:
                start = self._header["tile_data_offset"] + entry.offset
                return self._data[start : start + entry.length]
            offset, length = self._header["leaf_directory_offset"] + entry.offset, entry.length
        return None

    def _read_directory(self, offset: int, length: int) -> list[Entry]:
        return deserialize_directory(self._data[offset : offset + length])
