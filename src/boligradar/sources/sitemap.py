"""Finds the page of a case, or the cases at an address, through a sitemap of the agent's site."""

from __future__ import annotations

import html
import re
from typing import Protocol

from boligradar.model import Address
from boligradar.sources.base import PageChanged, SourceError
from boligradar.sources.values import link_form


class PageClient(Protocol):
    def get(self, path: str) -> str: ...


class Sitemap:
    """The links to the cases in one sitemap file. It is read at the first question, and only once.

    That also holds when it fails: each later question raises the same error, without a request.
    """

    def __init__(self, client: PageClient, path: str, link: re.Pattern[str]) -> None:
        """`link` matches the link of a case. Its group "case" is the case number.

        For `cases_at` it must also have the groups "street" and "postcode".
        """
        self._client = client
        self._path = path
        self._link = link
        self._links: dict[str, str] | SourceError | None = None

    def find(self, case: str) -> str | None:
        return self.links.get(case)

    def cases_at(self, address: Address) -> list[str]:
        """The cases whose link has this address. It can be more than one, and some can be old.

        A home is not found when its link has another form of the address, such as one with a village.
        """
        wanted = (_street(address.street), address.postcode)
        return [case for case, link in self.links.items() if self._place(link) == wanted]

    def _place(self, link: str) -> tuple[str, str] | None:
        match = self._link.fullmatch(link)
        if match is None or match["street"] is None:
            return None
        return _street(match["street"]), match["postcode"]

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


def _street(text: str) -> str:
    """The street, number, floor and door without the signs between them, except between two numbers."""
    return re.sub(r"(?<!\d)-|-(?!\d)", "", link_form(text))


def parse_sitemap(text: str, link: re.Pattern[str], path: str) -> dict[str, str]:
    """The link of each case, by case number."""
    places = (html.unescape(place) for place in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text))
    links = {match["case"]: place for place in places if (match := link.fullmatch(place))}
    if not links:
        raise PageChanged(f"the sitemap {path}", "a link to a case")
    return links
