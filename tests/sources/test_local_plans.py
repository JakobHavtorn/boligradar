import httpx2
import pytest

from boligradar.sources import local_plans
from boligradar.sources.base import FileRefused, PageMissing, SourceBlocked, SourceUnavailable
from boligradar.sources.local_plans import SITE, LocalPlanClient, is_plan_link, pause
from boligradar.sources.polite import USER_AGENT, PoliteClient

FILE = httpx2.Response(200, content=b"%PDF", headers={"Content-Type": "application/pdf"})


class Archive:
    """An invented archive that remembers its requests and the pauses between them."""

    def __init__(self, **answers):
        self.log = []
        self._answers = answers

    def client(self):
        return LocalPlanClient(self.log.append, httpx2.MockTransport(self._reply))

    def _reply(self, request):
        assert request.headers["User-Agent"] == USER_AGENT
        self.log.append(str(request.url))
        return self._answers.get(request.url.path.strip("/"), FILE)


def test_it_never_waits_less_than_ten_seconds_and_has_no_fixed_beat():
    pauses = [pause() for _ in range(2_000)]
    assert min(pauses) >= 10
    assert max(pauses) <= 13
    assert len(set(pauses)) > 1_000


def test_it_asks_one_at_a_time_with_a_pause_and_without_robots():
    archive = Archive()
    client = archive.client()
    assert client.fetch(f"{SITE}/a") == b"%PDF"
    client.fetch(f"{SITE}/b")
    first, wait, second = archive.log
    assert (first, second) == (f"{SITE}/a", f"{SITE}/b")
    assert 10 <= wait <= 13


@pytest.mark.parametrize(
    "site",
    [
        "https://source.example",
        "https://plandata.dk",
        "https://dokument.plandata.dk.example",
        "http://dokument.plandata.dk",
    ],
)
def test_every_other_site_is_still_asked_and_obeyed(site):
    asked = []

    def refuse_all(request):
        asked.append(request.url.path)
        return httpx2.Response(200, text="User-agent: *\nDisallow: /")

    client = PoliteClient(site, transport=httpx2.MockTransport(refuse_all), sleep=lambda _: None)
    with pytest.raises(SourceBlocked, match="robots"):
        client.download("/a")
    assert asked == ["/robots.txt"]


@pytest.mark.parametrize(
    "url",
    [
        None,
        "",
        "http://dokument.plandata.dk/a",
        "https://dokument.plandata.dk.example/a",
        "https://example.com/a",
        "https://dokument.plandata.dk@example.com/a",
    ],
)
def test_it_opens_only_links_to_the_archive(url):
    assert not is_plan_link(url)
    archive = Archive()
    with pytest.raises(ValueError, match="outside"):
        archive.client().fetch(url or "")
    assert archive.log == []


def to(target):
    return httpx2.Response(302, headers={"Location": target})


def test_a_redirect_stays_in_the_archive_and_waits_too():
    archive = Archive(a=to("/b"))
    assert archive.client().fetch(f"{SITE}/a") == b"%PDF"
    first, wait, second = archive.log
    assert (first, second) == (f"{SITE}/a", f"{SITE}/b")
    assert wait >= 10
    away = Archive(a=to("https://example.com/b"))
    with pytest.raises(FileRefused, match="another site"):
        away.client().fetch(f"{SITE}/a")
    assert away.log == [f"{SITE}/a"]


def test_a_circle_of_redirects_ends():
    archive = Archive(a=to("/a"))
    with pytest.raises(SourceUnavailable, match="302"):
        archive.client().fetch(f"{SITE}/a")
    assert archive.log.count(f"{SITE}/a") == 4


@pytest.mark.parametrize(
    "answer", [httpx2.Response(403), httpx2.Response(429), httpx2.Response(200, html="Just a moment...")]
)
def test_a_refusal_stops_all_later_requests(answer):
    archive = Archive(a=answer)
    client = archive.client()
    for path in "ab":
        with pytest.raises(SourceBlocked):
            client.fetch(f"{SITE}/{path}")
    assert archive.log == [f"{SITE}/a"]


def test_a_fault_of_one_file_can_be_told_from_a_fault_of_the_site(monkeypatch):
    monkeypatch.setattr(local_plans, "LARGEST", 3)
    answers = {
        "gone": httpx2.Response(404),
        "page": httpx2.Response(200, html="x"),
        "down": httpx2.Response(500),
    }
    for path, error in (("gone", PageMissing), ("page", FileRefused), ("large", FileRefused)):
        with pytest.raises(error):
            Archive(**answers).client().fetch(f"{SITE}/{path}")
    with pytest.raises(SourceUnavailable) as caught:
        Archive(**answers).client().fetch(f"{SITE}/down")
    assert type(caught.value) is SourceUnavailable
