"""Finds the page of a case through a sitemap of the agent's site."""

from __future__ import annotations

import html
import re
from typing import Protocol

from boligradar.sources.base import PageChanged, SourceError


class PageClient(Protocol):
    def get(self, path: str) -> str: ...


class Sitemap:
    """The links to the cases in one sitemap file. It is read at the first question, and only once.

    That also holds when it fails: each later question raises the same error, without a request.
    """

    def __init__(self, client: PageClient, path: str, link: re.Pattern[str]) -> None:
        """`link` matches the link of a case, and its first group is the case number."""
        self._client = client
        self._path = path
        self._link = link
        self._links: dict[str, str] | SourceError | None = None

    def find(self, case: str) -> str | None:
        return self.links.get(case)

    @property
    def links(self) -> dict[str, str]:
        """The link of each case, by case number."""
        if self._links is None:
            try:
                self._links = parse_sitemap(self._client.get(self._path), self._link, self._path)
            except SourceError as error:
                self._links = error
        if isinstance(self._links, SourceError):
            raise self._links
        return self._links


def parse_sitemap(text: str, link: re.Pattern[str], path: str) -> dict[str, str]:
    """The link of each case, by case number."""
    places = (html.unescape(place) for place in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text))
    links = {match[1]: place for place in places if (match := link.fullmatch(place))}
    if not links:
        raise PageChanged(f"the sitemap {path}", "a link to a case")
    return links
