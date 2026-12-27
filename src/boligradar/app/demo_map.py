"""An invented map provider: a world of land without streets. It sends no request."""

from __future__ import annotations

import gzip

import httpx2
from pmtiles.tile import Compression, Entry, TileType
from pmtiles.writer import finalize_header

from boligradar.basemap.download import LIST_OF_BUILDS

_MAX_ZOOM = 15


def _field(number: int, content: bytes) -> bytes:
    """A field with bytes in the Protocol Buffers format. The content must be shorter than 128 bytes."""
    return bytes([number << 3 | 2, len(content)]) + content


def _land() -> bytes:
    """A vector tile that is all land: https://github.com/mapbox/vector-tile-spec/tree/master/2.1"""
    # Start at 0, 0. Draw lines to the right, down and to the left, each 4096 long. Close the shape.
    outline = bytes([9, 0, 0, 26, 0x80, 0x40, 0, 0, 0x80, 0x40, 0xFF, 0x3F, 0, 15])
    polygon = bytes([3 << 3, 3]) + _field(4, outline)
    extent, version = bytes([5 << 3, 0x80, 0x20]), bytes([15 << 3, 2])
    return _field(3, _field(1, b"earth") + _field(2, polygon) + extent + version)


def _world() -> bytes:
    tile = gzip.compress(_land(), mtime=0)
    header: dict[str, object] = {"tile_compression": Compression.GZIP, "tile_type": TileType.MVT}
    # The tiles of each zoom level follow those of the level before it.
    entries = [Entry((4**zoom - 1) // 3, 0, len(tile), 4**zoom) for zoom in range(_MAX_ZOOM + 1)]
    count = sum(entry.run_length for entry in entries)
    beginning: tuple[bytes, ...] = finalize_header(header, count, entries, 1, {}, True, len(tile))
    # A real file is longer than the first part that a reader asks for.
    return (b"".join(beginning) + tile).ljust(20_000, b"\0")


def invented_map_provider() -> httpx2.MockTransport:
    world = _world()

    def answer(request: httpx2.Request) -> httpx2.Response:
        if str(request.url) == LIST_OF_BUILDS:
            return httpx2.Response(200, json=[{"key": "20260101.pmtiles"}, {"key": "20260102.pmtiles"}])
        first, last = request.headers["Range"].removeprefix("bytes=").split("-")
        return httpx2.Response(206, content=world[int(first) : int(last) + 1])

    return httpx2.MockTransport(answer)
