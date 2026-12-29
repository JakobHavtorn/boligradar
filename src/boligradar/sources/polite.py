"""An HTTP client that follows the rules for collecting in SPEC.md."""

from __future__ import annotations

import contextlib
import random
import time
from collections.abc import Callable
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import httpx2

from boligradar.sources.base import FileRefused, PageMissing, SourceBlocked, SourceUnavailable

USER_AGENT = "boligradar (+https://github.com/JakobHavtorn/boligradar)"
PAUSE_SECONDS = 3.0  # the mean pause between two requests to one site
_PAUSE_SPREAD = 0.5  # the standard deviation of the pause
_PAUSE_LIMITS = (1.0, 5.0)  # a pause outside these seconds is drawn again; they lie evenly around the mean
# The only sites whose robots.txt we do not ask. Such a site is off by default, and each user needs a
# permission to switch it on. See "Rules for collecting" in SPEC.md.
_WITHOUT_ROBOTS = {"https://dokument.plandata.dk"}
_KEPT_HEADERS = {"content-type", "location"}  # The others can tell how the bytes were packed.
_REDIRECTS = {301, 302, 303, 307, 308}
_BOT_CHECK_MARKS = ("cf-challenge", "challenge-platform", "Just a moment...", "g-recaptcha-response")


def varied_pause(numbers: random.Random | None = None) -> Callable[[], float]:
    """Pauses from a normal distribution around PAUSE_SECONDS, drawn again until they fall within the limits.

    The limits lie evenly around the mean, so the mean stays PAUSE_SECONDS.
    """
    numbers = numbers or random.Random()
    low, high = _PAUSE_LIMITS

    def pause() -> float:
        while not low <= (seconds := numbers.gauss(PAUSE_SECONDS, _PAUSE_SPREAD)) <= high:
            pass
        return seconds

    return pause


class PoliteClient:
    """Sends one request at a time to one site, with a pause between them. Use one client per run.

    It reads robots.txt before the first request, and stops for good when the site refuses it.
    """

    def __init__(
        self,
        site: str,
        pause: float | Callable[[], float] | None = None,
        transport: httpx2.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """`pause` is fixed seconds, or a function that gives the next pause. None gives `varied_pause()`."""
        self._site = site
        self._pause = varied_pause() if pause is None else pause
        self._sleep = sleep
        self._http = httpx2.Client(
            headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=False, transport=transport
        )
        self._robots: RobotFileParser | None = None
        self._refused: SourceBlocked | None = None
        self._sent = 0

    def get(self, path: str) -> str:
        return self._text(self._request("GET", path))

    def post(self, path: str, body: object) -> str:
        return self._text(self._request("POST", path, body))

    def download(self, path: str, largest: int | None = None, redirects: int = 0) -> bytes:
        """A file, such as a photo. Raises FileRefused when it has more bytes than `largest`, or is a page.

        It follows this many redirects, and only on the same site.
        """
        response = self._request("GET", path, largest=largest, redirects=redirects)
        if response.headers.get("Content-Type", "").startswith("text/"):
            self._text(response)  # It can be a bot check.
            raise FileRefused(f"{response.url} is a page, and not a file")
        return response.content

    def _text(self, response: httpx2.Response) -> str:
        if any(mark in response.text for mark in _BOT_CHECK_MARKS):
            raise self._refuse(f"{response.url} answered with a bot check")
        return response.text

    def _request(
        self,
        method: str,
        path: str,
        body: object = None,
        largest: int | None = None,
        redirects: int = 0,
    ) -> httpx2.Response:
        if self._refused:
            raise self._refused
        url = urljoin(self._site, path)
        if not url.startswith(self._site + "/"):
            raise ValueError(f"{url} is outside {self._site}")
        if not self._rules().can_fetch(USER_AGENT, url):
            raise self._refuse(f"robots.txt of {self._site} does not allow {path}")
        response = self._send(method, url, body, largest)
        if redirects and response.status_code in _REDIRECTS:
            target = urljoin(url, response.headers.get("Location", ""))
            if not target.startswith(self._site + "/"):
                raise FileRefused(f"{url} leads to another site")
            return self._request(method, target, body, largest, redirects - 1)
        if response.status_code == 404:
            raise PageMissing(f"{url} answered 404")
        if response.status_code != 200:
            raise SourceUnavailable(f"{url} answered {response.status_code}")
        return response

    def _rules(self) -> RobotFileParser:
        if self._robots is None and self._site in _WITHOUT_ROBOTS:
            self._robots = RobotFileParser()
            self._robots.parse([])
        if self._robots is None:
            response = self._send("GET", f"{self._site}/robots.txt")
            if response.status_code not in (200, 404):
                raise SourceUnavailable(f"robots.txt of {self._site} answered {response.status_code}")
            self._robots = RobotFileParser()
            self._robots.parse(response.text.splitlines() if response.status_code == 200 else [])
        return self._robots

    def _send(
        self, method: str, url: str, body: object = None, largest: int | None = None
    ) -> httpx2.Response:
        if self._sent:
            self._sleep(self._pause() if callable(self._pause) else self._pause)
        self._sent += 1
        try:
            response = self._read(self._http.build_request(method, url, json=body), largest)
        except httpx2.HTTPError as error:
            raise SourceUnavailable(f"{url} did not answer: {error}") from error
        if response.status_code in (403, 429):
            raise self._refuse(f"{url} answered {response.status_code}")
        return response

    def _read(self, request: httpx2.Request, largest: int | None) -> httpx2.Response:
        """Stops in the middle of an answer that is too large. Raises FileRefused."""
        response = self._http.send(request, stream=largest is not None)
        if largest is None:
            return response
        data = bytearray()
        with contextlib.closing(response):
            for part in response.iter_bytes():
                data += part
                if len(data) > largest:
                    raise FileRefused(f"{request.url} has more than {largest // 1_000_000} MB")
        kept = {key: value for key, value in response.headers.items() if key.lower() in _KEPT_HEADERS}
        return httpx2.Response(response.status_code, headers=kept, content=bytes(data), request=request)

    def _refuse(self, reason: str) -> SourceBlocked:
        self._refused = SourceBlocked(reason)
        return self._refused
