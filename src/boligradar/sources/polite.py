"""An HTTP client that follows the rules for collecting in SPEC.md."""

from __future__ import annotations

import time
from collections.abc import Callable
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import httpx2

from boligradar.sources.base import PageMissing, SourceBlocked, SourceUnavailable

USER_AGENT = "boligradar (+https://github.com/JakobHavtorn/boligradar)"
PAUSE_SECONDS = 3.0
_BOT_CHECK_MARKS = ("cf-challenge", "challenge-platform", "Just a moment...", "g-recaptcha-response")


class PoliteClient:
    """Sends one request at a time to one site, with a pause between them. Use one client per run.

    It reads robots.txt before the first request, and stops for good when the site refuses it.
    """

    def __init__(
        self,
        site: str,
        pause: float = PAUSE_SECONDS,
        transport: httpx2.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._site = site
        self._pause = pause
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

    def download(self, path: str) -> bytes:
        """A file, such as a photo. Raises SourceUnavailable when the answer is a page."""
        response = self._request("GET", path)
        if response.headers.get("Content-Type", "").startswith("text/"):
            self._text(response)  # It can be a bot check.
            raise SourceUnavailable(f"{response.url} is a page, and not a file")
        return response.content

    def _text(self, response: httpx2.Response) -> str:
        if any(mark in response.text for mark in _BOT_CHECK_MARKS):
            raise self._refuse(f"{response.url} answered with a bot check")
        return response.text

    def _request(self, method: str, path: str, body: object = None) -> httpx2.Response:
        if self._refused:
            raise self._refused
        url = urljoin(self._site, path)
        if not url.startswith(self._site + "/"):
            raise ValueError(f"{url} is outside {self._site}")
        if not self._rules().can_fetch(USER_AGENT, url):
            raise self._refuse(f"robots.txt of {self._site} does not allow {path}")
        response = self._send(method, url, body)
        if response.status_code == 404:
            raise PageMissing(f"{url} answered 404")
        if response.status_code != 200:
            raise SourceUnavailable(f"{url} answered {response.status_code}")
        return response

    def _rules(self) -> RobotFileParser:
        if self._robots is None:
            response = self._send("GET", f"{self._site}/robots.txt")
            if response.status_code not in (200, 404):
                raise SourceUnavailable(f"robots.txt of {self._site} answered {response.status_code}")
            self._robots = RobotFileParser()
            self._robots.parse(response.text.splitlines() if response.status_code == 200 else [])
        return self._robots

    def _send(self, method: str, url: str, body: object = None) -> httpx2.Response:
        if self._sent:
            self._sleep(self._pause)
        self._sent += 1
        try:
            response = self._http.request(method, url, json=body)
        except httpx2.HTTPError as error:
            raise SourceUnavailable(f"{url} did not answer: {error}") from error
        if response.status_code in (403, 429):
            raise self._refuse(f"{url} answered {response.status_code}")
        return response

    def _refuse(self, reason: str) -> SourceBlocked:
        self._refused = SourceBlocked(reason)
        return self._refused
