import httpx2
import pytest
from tests.travel.invented_provider import DAY_FILE, provider

from boligradar.travel.geofabrik import SOURCE, download_network
from boligradar.travel.network import NetworkError, find_network


def download(folder, transport, report=lambda *_: None):
    download_network(folder, report, transport=transport, sleep=lambda _: None)


def test_goes_on_where_a_broken_download_stopped(tmp_path, roads_file):
    asked: list[tuple[str, str | None]] = []
    seen = []
    download(tmp_path, provider(roads_file, cut=100, asked=asked), lambda *now: seen.append(now))
    assert asked == [(SOURCE, None), (DAY_FILE, None), (DAY_FILE, "bytes=100-")]
    assert find_network(tmp_path)
    assert seen[0] == (100, len(roads_file))
    assert seen[-1] == (len(roads_file), len(roads_file))


@pytest.mark.parametrize(("status", "questions"), [(404, 1), (403, 1), (503, 3)])
def test_a_refusal_ends_it_and_a_fault_is_tried_three_times(tmp_path, status, questions):
    asked = []

    def refuse(request):
        asked.append(request)
        return httpx2.Response(status)

    with pytest.raises(NetworkError, match=str(status)):
        download(tmp_path, httpx2.MockTransport(refuse))
    assert len(asked) == questions
    assert list(tmp_path.iterdir()) == []


def test_the_user_can_stop_the_download(tmp_path, roads_file):
    class Stopped(Exception):
        pass

    def stop(*_):
        raise Stopped

    with pytest.raises(Stopped):
        download(tmp_path, provider(roads_file), stop)
    assert list(tmp_path.iterdir()) == []
