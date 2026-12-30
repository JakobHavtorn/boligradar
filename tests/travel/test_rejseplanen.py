from datetime import date

import httpx2
import pytest
from tests.travel.invented_provider import provider

from boligradar.travel.geofabrik import download_network
from boligradar.travel.network import NetworkError, build_network, find_network
from boligradar.travel.rejseplanen import SOURCE, download_timetables

CHANGED = "Fri, 01 Jan 2027 06:00:00 GMT"


def rejseplanen(timetables, asked=None, changed=CHANGED):
    """Gives the file, or 304 when it did not change since the time in the question."""

    def answer(request):
        assert str(request.url) == SOURCE
        since = request.headers.get("If-Modified-Since")
        if asked is not None:
            asked.append(since)
        if since == changed:
            return httpx2.Response(304)
        headers = {"Last-Modified": changed, "Content-Length": str(len(timetables))}
        return httpx2.Response(200, headers=headers, stream=httpx2.ByteStream(timetables))

    return httpx2.MockTransport(answer)


def download(folder, transport, report=lambda *_: None):
    download_timetables(
        folder, report, transport=transport, sleep=lambda _: None, today=lambda: date(2027, 1, 1)
    )


@pytest.fixture
def roads_only(tmp_path, roads_file):
    build_network(tmp_path, lambda file: file.write_bytes(roads_file))
    return tmp_path


def test_timetables_build_the_network_again_from_its_roads(roads_only, timetables_file):
    before = find_network(roads_only)
    download(roads_only, rejseplanen(timetables_file.read_bytes()))
    after = find_network(roads_only)
    assert after.tiles != before.tiles
    assert not before.tiles.exists()  # the older network is gone
    assert after.info.timetables.changed == CHANGED
    assert after.info.timetables.weekday == date(2027, 1, 6)
    assert sorted(file.name for file in roads_only.iterdir()) == [after.tiles.parent.name]


def test_the_same_timetables_are_not_downloaded_again(roads_only, timetables_file):
    asked: list[str | None] = []
    download(roads_only, rejseplanen(timetables_file.read_bytes(), asked))
    network = find_network(roads_only)
    download(roads_only, rejseplanen(timetables_file.read_bytes(), asked))
    assert asked == [None, CHANGED]
    assert find_network(roads_only).tiles == network.tiles


def test_new_roads_keep_the_timetables(roads_only, roads_file, timetables_file):
    download(roads_only, rejseplanen(timetables_file.read_bytes()))

    download_network(roads_only, lambda *_: None, transport=provider(roads_file), sleep=lambda _: None)
    assert find_network(roads_only).info.timetables.changed == CHANGED


def test_timetables_need_the_roads_first(tmp_path, timetables_file):
    with pytest.raises(NetworkError, match="roads first"):
        download(tmp_path, rejseplanen(timetables_file.read_bytes()))


def test_a_file_that_is_not_timetables_leaves_the_network_as_it_was(roads_only):
    before = find_network(roads_only)
    with pytest.raises(NetworkError, match="cannot read"):
        download(roads_only, rejseplanen(b"not a zip"))
    assert find_network(roads_only).tiles == before.tiles
    assert sorted(file.name for file in roads_only.iterdir()) == [before.tiles.parent.name]


@pytest.mark.parametrize(("status", "questions"), [(403, 1), (503, 3)])
def test_a_refusal_ends_it_and_a_fault_is_tried_three_times(roads_only, status, questions):
    asked = []

    def refuse(request):
        asked.append(request)
        return httpx2.Response(status)

    with pytest.raises(NetworkError, match=str(status)):
        download(roads_only, httpx2.MockTransport(refuse))
    assert len(asked) == questions
