import os
from io import BytesIO

import httpx2
import pytest
from PIL import Image
from tests.registers.map_answers import SITE

from boligradar.model import NoiseLevel
from boligradar.registers.base import Found, Unavailable
from boligradar.registers.coordinates import to_metres
from boligradar.registers.courier import Courier
from boligradar.registers.noise import NoiseRegister

LIVE = "BOLIGRADAR_LIVE_MAP_SERVICES"
YELLOW, ORANGE, RED, GREEN = (253, 253, 0), (253, 151, 0), (253, 49, 0), (151, 253, 0)
TOWN, TOWN_AT_NIGHT = "dk_noise2022_vej_1_5m", "dk_noise2022_vej_nat_1_5m"
RAIL = "dk_noise2022_jernbane_1_5m"
QUIET = NoiseLevel(day=None, night=None, nearby=None)


def picture_of(question, areas):
    """The asked square of a map with coloured areas, each with its first and last metre east of `SITE`."""
    metres, (east, _) = 1.6, to_metres(*SITE.point)
    left = 120_000 + int(question["tilecol"]) * 256 * metres
    picture = Image.new("RGBA", (256, 256))
    for start, end, colour, *opacity in areas:
        first, last = (round((east + one - left) / metres) for one in (start, end))
        picture.paste((*colour, *(opacity or [179])), (max(first, 0), 0, max(min(last, 256), 0), 256))
    content = BytesIO()
    picture.save(content, "PNG")
    return content.getvalue()


def ask(sites=(SITE,), **layers):
    asked = []

    def answer(request):
        question = dict(request.url.params)
        asked.append(question)
        areas = layers.get(question["layer"].removeprefix("theme-"), [])
        return httpx2.Response(
            200, content=areas if isinstance(areas, bytes) else picture_of(question, areas)
        )

    register = NoiseRegister(Courier("Prøve", "https://map.example", httpx2.MockTransport(answer)))
    return register.lookup(list(sites)), asked


def test_the_loudest_spot_at_the_wall_counts():
    """The map has no level inside the building, where the point of an address often is."""
    areas = [(-60, -5, YELLOW), (5, 30, ORANGE), (30, 60, RED)]
    [answer], _ = ask(**{TOWN: areas, TOWN_AT_NIGHT: [(5, 60, GREEN)]})
    assert answer.value.road == NoiseLevel(day=60, night=50, nearby=65)
    assert (answer.value.rail, answer.value.airport) == (QUIET, QUIET)


def test_a_loud_railway_close_to_a_quiet_house_shows():
    """A cutting or a barrier keeps the noise from the house, and the garden can still have it."""
    [answer], _ = ask(
        **{RAIL: [(16, 35, YELLOW), (35, 90, RED)], "dk_noise2022_jernbane_nat_1_5m": [(6, 35, GREEN)]}
    )
    assert answer.value.rail == NoiseLevel(day=None, night=50, nearby=65)


def test_a_quiet_place_in_a_mapped_town_differs_from_a_place_that_is_not_mapped():
    [quiet], _ = ask(**{TOWN: [(100, 200, YELLOW)]})
    [not_mapped], _ = ask(**{TOWN: [(400, 500, YELLOW)]})
    [large_road], _ = ask(dk_noise2022_stoerre_veje_1_5m=[(-20, 20, RED)])
    levels = [(one.value.road.day, one.value.all_roads_mapped) for one in (quiet, not_mapped, large_road)]
    assert levels == [(None, True), (None, False), (65, False)]


def test_the_map_has_all_roads_in_the_towns_around_copenhagen():
    [answer], _ = ask([SITE.model_copy(update={"municipality": "157"})])
    assert answer.value.all_roads_mapped


def test_the_faint_rim_and_the_mixed_edge_of_an_area_have_no_level():
    edge = [(-20, 2, YELLOW), (2, 5, (253, 200, 0)), (5, 20, ORANGE, 60)]
    [answer], _ = ask(**{TOWN: edge})
    assert answer.value.road.day == 55


@pytest.mark.parametrize("strange", [[(-20, 20, (9, 9, 9))], b"<html>Busy</html>"])
def test_a_new_colour_or_another_answer_is_a_fault_and_not_a_quiet_place(strange):
    [answer], _ = ask(**{RAIL: strange})
    assert answer == Unavailable("Prøve gave an answer that we cannot read.")


def test_neighbours_share_their_pictures():
    _, alone = ask()
    _, together = ask([SITE, SITE])
    assert len(together) == len(alone)


@pytest.mark.skipif(LIVE not in os.environ, reason=f"set {LIVE} to call the real services")
def test_the_real_map_still_answers_as_expected():
    """The town hall square of Copenhagen is beside one of the busiest streets of the country."""
    square = SITE.model_copy(update={"municipality": "101", "point": (12.5697, 55.6757)})
    [answer] = NoiseRegister().lookup([square])
    assert isinstance(answer, Found)
    assert answer.value.road.day >= 65
