import gzip

import httpx2
import pytest
from pmtiles.tile import Compression, Entry, TileType, zxy_to_tileid
from pmtiles.writer import finalize_header

from boligradar.basemap.archive import MapArchive
from boligradar.basemap.download import Box, DownloadError, download_map


def content(archive, *tile):
    packed = archive.tile(*tile)
    return packed and gzip.decompress(packed)


BOX = Box(9.0, 55.0, 10.0, 56.0)
INSIDE, OUTSIDE = (6, 33, 20), (6, 10, 20)  # tiles as zoom, column and row


class Provider:
    """A small world. Each tile says its own number, except the sea, which all share."""

    def __init__(self, zooms=9, **changes):
        tiles = [
            (zxy_to_tileid(z, x, y), b"sea" if x % 3 == 0 else f"{z}/{x}/{y}".encode())
            for z in range(zooms)
            for x in range(1 << z)
            for y in range(1 << z)
        ]
        data = b""
        entries: list[Entry] = []
        known: dict[bytes, int] = {}
        for number, tile in sorted(tiles):
            packed = gzip.compress(tile, mtime=0)
            if packed not in known:
                known[packed] = len(data)
                data += packed
            last = entries[-1] if entries else None
            if last and last.offset == known[packed] and last.tile_id + last.run_length == number:
                last.run_length += 1
            else:
                entries.append(Entry(number, known[packed], len(packed), 1))
        header = {"tile_compression": Compression.GZIP, "tile_type": TileType.MVT}
        beginning = finalize_header(header, len(tiles), entries, len(known), {"name": "x"}, True, len(data))
        self.has_leaves = header["leaf_directory_length"] > 0
        self.world = b"".join(beginning) + data
        self.sent = 0
        self.requests = []
        self.answers = []  # what to answer to the next requests for a part of the world
        self.builds = [{"key": "20260102.pmtiles"}, {"key": "20260101.pmtiles"}]

    def answer(self, request):
        self.requests.append(str(request.url))
        if request.url.path.endswith("builds.json"):
            return httpx2.Response(200, json=self.builds)
        if self.answers and (answer := self.answers.pop(0)):
            if isinstance(answer, Exception):
                raise answer
            return answer
        first, last = map(int, request.headers["Range"].removeprefix("bytes=").split("-"))
        part = self.world[first : last + 1]
        self.sent += len(part)
        return httpx2.Response(206, content=part)

    def download(self, file, report=lambda done, total: None):
        download_map(file, report, [BOX], httpx2.MockTransport(self.answer), sleep=lambda seconds: None)


@pytest.fixture(scope="module")
def world():
    return Provider()


@pytest.fixture
def provider(world):
    provider = object.__new__(Provider)
    provider.__dict__ = {**world.__dict__, "sent": 0, "requests": [], "answers": []}
    return provider


def test_the_file_has_the_tiles_of_the_box_and_no_others(provider, tmp_path):
    assert provider.has_leaves  # so that the test covers directories inside directories
    provider.download(tmp_path / "map")
    archive = MapArchive(tmp_path / "map")
    assert archive.info == ("20260102", (tmp_path / "map").stat().st_size)
    assert provider.requests[1].endswith("/20260102.pmtiles")
    for zoom, x, y in [(0, 0, 0), INSIDE, (8, 134, 80)]:
        expected = b"sea" if x % 3 == 0 else f"{zoom}/{x}/{y}".encode()
        assert content(archive, zoom, x, y) == expected
    assert archive.tile(*OUTSIDE) is None
    # Not a tile at all, or finer than the map.
    assert [archive.tile(*one) for one in [(2, 4, 0), (2, 0, -1), (-1, 0, 0), (9, 268, 160)]] == [None] * 4


def test_the_report_ends_with_everything(provider, tmp_path):
    reports = []
    provider.download(tmp_path / "map", lambda done, total: reports.append((done, total)))
    assert reports[0][0] == 0
    assert reports[-1][0] == reports[-1][1] > 0


def test_a_broken_connection_gets_a_new_chance(provider, tmp_path):
    provider.answers = [None, httpx2.ReadError("gone"), httpx2.Response(206, content=b"short")]
    provider.download(tmp_path / "map")
    assert content(MapArchive(tmp_path / "map"), 8, 134, 80) == b"8/134/80"


@pytest.mark.parametrize(
    ("answers", "message"),
    [
        ([httpx2.Response(200, content=b"the whole world")], "answered 200"),
        ([None, httpx2.Response(403)], "answered 403"),
        ([httpx2.ConnectError("down")] * 4, "did not answer"),
    ],
)
def test_a_failed_download_keeps_the_earlier_map(provider, tmp_path, answers, message):
    provider.download(tmp_path / "map")
    before = (tmp_path / "map").read_bytes()
    provider.answers = answers
    with pytest.raises(DownloadError, match=message):
        provider.download(tmp_path / "map")
    assert (tmp_path / "map").read_bytes() == before
    assert [file.name for file in tmp_path.iterdir()] == ["map"]


@pytest.mark.parametrize("builds", [[], {"error": 1}, [{"name": "x"}]])
def test_a_strange_list_of_maps_is_an_error(provider, tmp_path, builds):
    provider.builds = builds
    with pytest.raises(DownloadError, match="no list of maps"):
        provider.download(tmp_path / "map")
