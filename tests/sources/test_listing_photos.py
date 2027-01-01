"""Which photos each reader finds. The invented pages have one of each kind that we have seen."""

import pytest
from tests.sources import (
    danbolig_pages,
    edc_pages,
    home_pages,
    lokalbolig_pages,
    mindworking_pages,
    nybolig_pages,
    test_byens_bolig,
    test_danbolig,
    test_edc,
    test_home,
    test_lokalbolig,
    test_mindworking,
    test_nybolig,
    test_realmaeglerne,
)

from boligradar.model import Photo
from boligradar.sources.photos import photos

SERVER = "https://agent.mindworking.eu"
EXAMPLES = [
    (
        lambda: test_danbolig.read(danbolig_pages.listing_page()),
        [
            ("https://cdn.danbolig.dk/?image=/properties/one.jpg&width=1200", "Terrasse", False),
            ("https://cdn.danbolig.dk/?image=/properties/two.jpg&width=1200", None, False),
            ("https://danbolig.mindworking.eu/api/plan/true?w=1200", "Stueplan", True),
        ],
    ),
    (
        lambda: test_danbolig.read(
            danbolig_pages.listing_page(photos=danbolig_pages.GALLERY_PHOTOS, gallery=danbolig_pages.GALLERY)
        ),
        [
            *((f"{one.partition('?')[0]}?w=1200", None, False) for one in danbolig_pages.GALLERY),
            ("https://danbolig.mindworking.eu/api/plan/true?w=1200", "Stueplan", True),
        ],
    ),
    (
        lambda: test_home.read(home_pages.listing_page()),
        [
            (f"{home_pages.MEDIA}/one?w=1200", "Køkken", False),
            (f"{home_pages.MEDIA}/plan?w=1200", None, True),
        ],
    ),
    (
        lambda: test_nybolig.read(nybolig_pages.listing_page()),
        [
            (f"{nybolig_pages.MEDIA}/one?w=1200", "Køkken", False),
            (f"{nybolig_pages.MEDIA}/plan?w=1200", None, True),
        ],
    ),
    (
        lambda: test_edc.read(edc_pages.listing_page()),
        [
            ("https://billeder.edc.dk/edcmedia/one_1080.jpg", None, False),
            ("https://billeder.edc.dk/edcmedia/two_620.jpg", None, False),
            ("https://billeder.edc.dk/edcmedia/plan_1920.jpg", None, True),
        ],
    ),
    (
        lambda: test_lokalbolig.read(lokalbolig_pages.listing_page()),
        [
            ("https://lokalbolig.io/e/1200w/https://photos.example/one.jpg", "Køkken", False),
            ("https://lokalbolig.io/e/1200w/https://photos.example/plan.jpg", "Stueplan", True),
        ],
    ),
    (
        lambda: test_mindworking.read(),
        [
            (f"{mindworking_pages.MEDIA}/one?w=1200", "Køkken", False),
            (f"{mindworking_pages.MEDIA}/plan?w=1200", "Plantegning", True),
        ],
    ),
    (
        lambda: test_byens_bolig.read(),
        [
            ("https://mediaserver.prod.realequity.dk/images/1/Stue%201.jpg/lg", None, False),
            ("https://mediaserver.prod.realequity.dk/images/1/plan.jpg/lg", None, True),
        ],
    ),
    (
        lambda: test_realmaeglerne.read(test_realmaeglerne.page()),
        [
            (f"{test_realmaeglerne.MEDIA}/1/one.jpg/lg", None, False),
            (f"{test_realmaeglerne.MEDIA}/2/plan.jpg/xl", None, True),
        ],
    ),
]


@pytest.mark.parametrize(("read", "expected"), EXAMPLES)
def test_a_page_gives_its_photos_and_marks_the_floor_plans(read, expected):
    details = read()
    assert [(one.url, one.caption, one.is_floor_plan) for one in details.photos] == expected
    assert details.problems == ()


@pytest.mark.parametrize(
    "url",
    [
        "http://agent.mindworking.eu/a.jpg",
        "https://localhost/a.jpg",
        "https://cdn.danbolig.dk.example/a.jpg",
        "https://cdn.danbolig.dk@evil.example/a.jpg",
        "file:///etc/passwd",
    ],
)
def test_only_the_known_servers_of_the_agents_count(url):
    good = Photo(url=f"{SERVER}/a.jpg")
    assert photos([Photo(url=url), good, good]) == (good,)


@pytest.mark.parametrize(
    ("caption", "is_kept"),
    [
        ("Visualisering af køkken", False),
        ("Køkken, illustration", False),
        ("Eksempel på indretning", False),
        ("AI-genereret billede", False),
        ("Virtuelt møbleret stue", False),
        ("Virtuel fremvisning", True),
        ("Køkken i hvid", True),
    ],
)
def test_a_caption_can_say_that_a_picture_does_not_show_the_home(caption, is_kept):
    one = Photo(url=f"{SERVER}/one", caption=caption)
    assert (photos([one]) == (one,)) is is_kept
    plan = one.model_copy(update={"is_floor_plan": True})  # A plan is always a drawing.
    assert photos([plan]) == (plan,)
