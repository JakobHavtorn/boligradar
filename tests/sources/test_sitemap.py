import re

import pytest
from tests.sources.home_pages import sitemap

from boligradar.model import Address
from boligradar.sources.base import PageChanged, SourceUnavailable
from boligradar.sources.sitemap import Sitemap, parse_sitemap

LINK = "https://agent.example/house/a&b/7"
PATTERN = re.compile(r"https://agent\.example/house/.*/(?P<case>\d+)")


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


@pytest.mark.parametrize(
    ("street", "cases"),
    [
        ("Prøvevej 7 A", ["1", "2"]),
        ("prøvevej 7a", ["1", "2"]),
        ("Prøvevej 7", []),
        ("Müllers Allé 1, 12. tv.", ["3"]),
        ("Müllers Allé 11, 2. tv.", []),
        ("Aagade 3", ["4"]),
        ("Ågade 3", ["4"]),
    ],
)
def test_the_links_give_the_cases_at_an_address(street, cases):
    places = (
        "proevevej-7a-8000",
        "pr%C3%B8vevej-7-a-8000",
        "m%C3%BCllers-alle-1-12.-tv.-8000",
        "aagade-3-8000",
        "proevevej-7a-8200",
    )
    links = [f"https://agent.example/{place}/{number}" for number, place in enumerate(places, start=1)]
    pattern = re.compile(r"https://agent\.example/(?P<street>.+)-(?P<postcode>\d{4})/(?P<case>\d+)")
    pages = Sitemap(FakeClient(sitemap(*links)), "/a.xml", pattern)
    assert pages.cases_at(Address(street=street, postcode="8000", city="Aarhus C")) == cases
