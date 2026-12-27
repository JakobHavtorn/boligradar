import re

import pytest
from tests.sources.home_pages import sitemap

from boligradar.sources.base import PageChanged, SourceUnavailable
from boligradar.sources.sitemap import Sitemap, parse_sitemap

LINK = "https://agent.example/house/a&b/7"
PATTERN = re.compile(r"https://agent\.example/house/.*/(\d+)")


class FakeClient:
    def __init__(self, answer):
        self.answer = answer
        self.asked = []

    def get(self, path):
        self.asked.append(path)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def test_the_sitemap_gives_the_link_of_each_case():
    text = sitemap(LINK.replace("&", "&amp;"), "https://agent.example/house/", "https://agent.example/news/8")
    assert parse_sitemap(text, PATTERN, "/a.xml") == {"7": LINK}


def test_a_sitemap_without_a_case_has_changed():
    with pytest.raises(PageChanged, match=r"sitemap /a\.xml"):
        parse_sitemap("<html>", PATTERN, "/a.xml")


def test_the_file_is_read_once_and_only_when_somebody_asks():
    client = FakeClient(sitemap(LINK.replace("&", "&amp;")))
    pages = Sitemap(client, "/a.xml", PATTERN)
    assert client.asked == []
    assert (pages.find("7"), pages.find("8")) == (LINK, None)
    assert client.asked == ["/a.xml"]


def test_a_file_that_fails_is_not_asked_for_again():
    client = FakeClient(SourceUnavailable("answered 500"))
    pages = Sitemap(client, "/a.xml", PATTERN)
    for _ in range(2):
        with pytest.raises(SourceUnavailable):
            pages.find("7")
    assert len(client.asked) == 1
