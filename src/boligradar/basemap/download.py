"""Downloads the map of Denmark.

Protomaps publishes a map of the whole world as one file, each day. We ask for the parts of that file that
hold Denmark, so the provider sees one download of the country, and never where the user looks.

- The provider allows this use: https://docs.protomaps.com/basemaps/downloads
- The format: https://github.com/protomaps/PMTiles/blob/main/spec/v3/spec.md
"""

from __future__ import annotations

import gzip
import json
import math
import time
from bisect import bisect_left
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import NamedTuple

import httpx2
from pmtiles.tile import (
    Compression,
    Entry,
    HeaderDict,
    deserialize_directory,
    deserialize_header,
    zxy_to_tileid,
)
from pmtiles.writer import finalize_header

from boligradar.basemap.archive import BUILD

LIST_OF_BUILDS = "https://build-metadata.protomaps.dev/builds.json"
BUILDS = "https://build.protomaps.com"
USER_AGENT = "boligradar (+https://github.com/JakobHavtorn/boligradar)"
_START = 16_384  # The format promises that the header and the root directory are in the first part.
_LARGEST_GAP = 64_000  # To read some bytes that we do not need is cheaper than one more request.
_LARGEST_REQUEST = 8_000_000
_TRIES = 4


class Box(NamedTuple):
    """A part of the world, in degrees."""

    west: float
    south: float
    east: float
    north: float


DENMARK = (
    Box(8.0, 54.7, 10.95, 57.8),  # Jutland and Funen
    Box(10.95, 54.5, 12.75, 56.2),  # Zealand, Lolland and Falster
    Box(10.95, 56.6, 11.75, 57.4),  # Læsø and Anholt
    Box(14.6, 54.95, 15.25, 55.4),  # Bornholm
)


class DownloadError(Exception):
    """The map could not be downloaded. The message is for the user."""


class _Part(NamedTuple):
    offset: int
    length: int


def download_map(
    file: Path,
    report: Callable[[int, int], None],
    boxes: Iterable[Box] = DENMARK,
    transport: httpx2.BaseTransport | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Write the newest map of the boxes to `file`. An earlier map stays until the new one is complete.

    `report` gets the bytes that we have, and all bytes. When it raises, the download stops.
    """
    unfinished = file.with_name(f"{file.name}.part")
    headers = {"User-Agent": USER_AGENT}
    try:
        file.parent.mkdir(parents=True, exist_ok=True)
        with httpx2.Client(headers=headers, timeout=60, transport=transport) as http:
            build = _newest_build(http)
            world = _World(http, f"{BUILDS}/{build}.pmtiles", sleep)
            _write_extract(world, build, boxes, unfinished, report)
        unfinished.replace(file)
    except httpx2.HTTPError as error:
        raise DownloadError(f"The map provider did not answer ({type(error).__name__}).") from error
    except OSError as error:
        raise DownloadError(f"The map could not be stored: {error.strerror}.") from error
    finally:
        unfinished.unlink(missing_ok=True)


def _newest_build(http: httpx2.Client) -> str:
    reply = http.get(LIST_OF_BUILDS)
    try:
        reply.raise_for_status()
        newest: str = max(build["key"] for build in reply.json())
        return newest.removesuffix(".pmtiles")
    except (httpx2.HTTPStatusError, LookupError, TypeError, ValueError, AttributeError) as error:
        raise DownloadError("The map provider gave no list of maps that we can read.") from error


class _World:
    """The map of the whole world, on the provider's server. We only read parts of it."""

    def __init__(self, http: httpx2.Client, address: str, sleep: Callable[[float], None]) -> None:
        self._http = http
        self._address = address
        self._sleep = sleep
        start = self.read(_Part(0, _START))
        self.header: HeaderDict = deserialize_header(start[:127])
        if self.header["internal_compression"] is not Compression.GZIP or not self.header["clustered"]:
            raise DownloadError("The map has a form that we cannot read.")
        root = self.header["root_offset"]
        self._root = deserialize_directory(start[root : root + self.header["root_length"]])

    def read(self, part: _Part) -> bytes:
        """Read one part. A connection that breaks gets some new chances."""
        for left in reversed(range(_TRIES)):
            try:
                return self._request(part)
            except httpx2.TransportError:
                if left == 0:
                    raise
                self._sleep(2.0 ** (_TRIES - left))
        raise AssertionError("the last try returns or raises")

    def _request(self, part: _Part) -> bytes:
        headers = {"Range": f"bytes={part.offset}-{part.offset + part.length - 1}"}
        # As a stream, so that a server that ignores the range does not send the whole world.
        with self._http.stream("GET", self._address, headers=headers) as reply:
            if reply.status_code != 206:
                raise DownloadError(f"The map provider answered {reply.status_code}.")
            data = reply.read()
        if len(data) != part.length:
            raise httpx2.ReadError("the answer has another length than we asked for")
        return data

    def metadata(self) -> dict[str, object]:
        packed = self.read(_Part(self.header["metadata_offset"], self.header["metadata_length"]))
        found: dict[str, object] = json.loads(gzip.decompress(packed))
        return found

    def entries(self, wanted: list[int]) -> list[Entry]:
        """What the world has for the wanted tiles, which must be in order."""
        return list(self._within(self._root, wanted))

    def _within(self, directory: list[Entry], wanted: list[int]) -> Iterator[Entry]:
        """An entry covers a run of equal tiles, or points to a directory for all until the next entry."""
        inner = []
        for number, entry in enumerate(directory):
            if entry.run_length > 0:
                tiles = _between(wanted, entry.tile_id, entry.tile_id + entry.run_length)
                for first, count in _runs(tiles):
                    yield Entry(first, entry.offset, entry.length, count)
                continue
            is_last = number + 1 == len(directory)
            end = wanted[-1] + 1 if is_last else directory[number + 1].tile_id
            if tiles := _between(wanted, entry.tile_id, end):
                inner.append((entry, tiles))
        base = self.header["leaf_directory_offset"]
        parts = [_Part(base + entry.offset, entry.length) for entry, _ in inner]
        found = {part: data for request in _requests(parts) for part, data in self.read_all(request)}
        for part, (_, tiles) in zip(parts, inner, strict=True):
            yield from self._within(deserialize_directory(found[part]), tiles)

    def read_all(self, parts: list[_Part]) -> Iterator[tuple[_Part, bytes]]:
        """Read parts that lie close together with one request."""
        start = parts[0].offset
        data = self.read(_Part(start, parts[-1].offset + parts[-1].length - start))
        for part in parts:
            yield part, data[part.offset - start : part.offset - start + part.length]


def _write_extract(
    world: _World, build: str, boxes: Iterable[Box], file: Path, report: Callable[[int, int], None]
) -> None:
    wanted = _tiles(boxes, world.header["max_zoom"])
    entries = world.entries(wanted)
    # Equal tiles share their data. In the order of the world, neighbours stay close together.
    parts = sorted({_Part(entry.offset, entry.length) for entry in entries})
    moved: dict[_Part, int] = {}
    size = 0
    for part in parts:
        moved[part] = size
        size += part.length
    header: dict[str, object] = {**world.header, **_bounds(boxes)}
    beginning = finalize_header(
        header,
        sum(entry.run_length for entry in entries),
        [
            Entry(one.tile_id, moved[_Part(one.offset, one.length)], one.length, one.run_length)
            for one in entries
        ],
        len(parts),
        {**world.metadata(), BUILD: build},
        True,
        size,
    )
    done = 0
    report(done, size)
    with file.open("wb") as target:
        target.writelines(beginning)
        base = world.header["tile_data_offset"]
        for request in _requests([_Part(base + part.offset, part.length) for part in parts]):
            for part, data in world.read_all(request):
                target.write(data)
                done += part.length
            report(done, size)


def _requests(parts: Iterable[_Part]) -> Iterator[list[_Part]]:
    """Group parts, which must be in order, into requests that are few and not too large."""
    group: list[_Part] = []
    for part in parts:
        if group:
            end = group[-1].offset + group[-1].length
            is_far = part.offset - end > _LARGEST_GAP
            if is_far or part.offset + part.length - group[0].offset > _LARGEST_REQUEST:
                yield group
                group = []
        group.append(part)
    if group:
        yield group


def _between(wanted: list[int], first: int, end: int) -> list[int]:
    return wanted[bisect_left(wanted, first) : bisect_left(wanted, end)]


def _runs(tiles: Iterable[int]) -> Iterator[tuple[int, int]]:
    """The first tile and the length of each run of numbers without a gap."""
    first, count = 0, 0
    for tile in tiles:
        if count and tile == first + count:
            count += 1
            continue
        if count:
            yield first, count
        first, count = tile, 1
    if count:
        yield first, count


def _tiles(boxes: Iterable[Box], max_zoom: int) -> list[int]:
    """The numbers of all tiles that touch a box, in order."""
    found = set()
    for box in boxes:
        for zoom in range(max_zoom + 1):
            left, top = _tile_at(box.west, box.north, zoom)
            right, bottom = _tile_at(box.east, box.south, zoom)
            found |= {
                zxy_to_tileid(zoom, x, y) for x in range(left, right + 1) for y in range(top, bottom + 1)
            }
    return sorted(found)


def _tile_at(longitude: float, latitude: float, zoom: int) -> tuple[int, int]:
    """The column and row of a point in Web Mercator, which all web maps use."""
    size = 1 << zoom
    angle = math.radians(latitude)
    x = (longitude + 180) / 360 * size
    y = (1 - math.asinh(math.tan(angle)) / math.pi) / 2 * size
    return min(size - 1, int(x)), min(size - 1, int(y))


def _bounds(boxes: Iterable[Box]) -> dict[str, int]:
    """The outer edges, in the unit of the format: ten-millionths of a degree."""
    west, south, east, north = zip(*boxes, strict=True)
    edges = {"min_lon": min(west), "min_lat": min(south), "max_lon": max(east), "max_lat": max(north)}
    middle = {
        "center_lon": (edges["min_lon"] + edges["max_lon"]) / 2,
        "center_lat": (edges["min_lat"] + edges["max_lat"]) / 2,
    }
    return {f"{name}_e7": round(value * 10_000_000) for name, value in (edges | middle).items()}
