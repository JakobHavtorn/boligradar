import random

import httpx2
import pytest

from boligradar.sources.base import PageMissing, SourceBlocked, SourceUnavailable
from boligradar.sources.polite import PAUSE_SECONDS, USER_AGENT, PoliteClient, varied_pause

SITE = "https://source.example"


class Site:
    """An invented website that remembers its requests and the pauses between them."""

    def __init__(self, robots="User-agent: *\nDisallow: /private", answer=None):
        self.log = []
        self._robots = robots
        self._answer = answer or httpx2.Response(200, text="<html>homes</html>")

    def client(self):
        return PoliteClient(SITE, pause=3, transport=httpx2.MockTransport(self._reply), sleep=self.log.append)

    def _reply(self, request):
        self.log.append(request.url.path)
        assert request.headers["User-Agent"] == USER_AGENT
        return httpx2.Response(200, text=self._robots) if request.url.path == "/robots.txt" else self._answer


def test_reads_robots_first_and_pauses_between_requests():
    site = Site()
    client = site.client()
    client.get("/a")
    client.post("/b", {})
    assert site.log == ["/robots.txt", 3, "/a", 3, "/b"]


def test_the_user_agent_is_the_repository():
    assert "github.com/JakobHavtorn/boligradar" in USER_AGENT
    assert "@" not in USER_AGENT


def test_follows_robots():
    site = Site()
    with pytest.raises(SourceBlocked, match="robots"):
        site.client().get("/private/homes")
    assert site.log == ["/robots.txt"]


@pytest.mark.parametrize(
    "answer",
    [
        httpx2.Response(403),
        httpx2.Response(429),
        httpx2.Response(200, text="Just a moment..."),
    ],
)
def test_a_refusal_stops_all_later_requests(answer):
    site = Site(answer=answer)
    client = site.client()
    for _ in range(2):
        with pytest.raises(SourceBlocked):
            client.get("/a")
    assert site.log.count("/a") == 1


def test_another_error_does_not_mean_blocked():
    with pytest.raises(SourceUnavailable, match="500"):
        Site(answer=httpx2.Response(500)).client().get("/a")


def test_a_missing_page_can_be_told_from_other_errors():
    with pytest.raises(PageMissing, match="404"):
        Site(answer=httpx2.Response(404)).client().get("/a")


def test_no_answer_is_unavailable():
    def fail(request):
        raise httpx2.ConnectError("no network")

    with pytest.raises(SourceUnavailable, match="no network"):
        PoliteClient(SITE, transport=httpx2.MockTransport(fail)).get("/a")


def test_never_leaves_the_site():
    with pytest.raises(ValueError, match="outside"):
        Site().client().get("https://www.boligsiden.dk/home")


def test_a_file_comes_as_it_is_and_a_page_in_its_place_is_an_error():
    photo = httpx2.Response(200, content=b"\xff\xd8", headers={"Content-Type": "image/jpeg"})
    assert Site(answer=photo).client().download("/a.jpg") == b"\xff\xd8"
    with pytest.raises(SourceUnavailable, match="not a file"):
        Site().client().download("/a.jpg")
    with pytest.raises(SourceBlocked, match="bot check"):
        Site(answer=httpx2.Response(200, text="Just a moment...")).client().download("/a.jpg")


def test_the_pause_varies_around_3_seconds_within_1_and_5():
    pause = varied_pause(random.Random(7))
    pauses = [pause() for _ in range(20_000)]
    assert min(pauses) >= 1
    assert max(pauses) <= 5
    assert abs(sum(pauses) / len(pauses) - PAUSE_SECONDS) < 0.02
    assert len(set(pauses)) == len(pauses)


def test_a_pause_outside_the_limits_is_drawn_again():
    class Numbers(random.Random):
        def __init__(self):
            super().__init__()
            self.drawn = iter([0.4, 5.6, 2.5])

        def gauss(self, mu=0.0, sigma=1.0):
            return next(self.drawn)

    assert varied_pause(Numbers())() == 2.5


def test_the_client_varies_the_pause_by_default():
    site = Site()
    client = PoliteClient(SITE, transport=httpx2.MockTransport(site._reply), sleep=site.log.append)
    client.get("/a")
    client.get("/b")
    first, second = site.log[1], site.log[3]
    assert all(1 <= pause <= 5 for pause in (first, second))
    assert first != second
