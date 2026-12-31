import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from boligradar.app.api_schema import schema
from boligradar.app.home_page.surroundings_view import PartView
from boligradar.model import Nature, NatureArea, NatureType, OpenWater, OpenWaters, OpenWaterType


@pytest.fixture(scope="module")
def types():
    return schema()["components"]["schemas"]


def test_the_types_of_the_page_have_one_name_each(types):
    assert "HouseView" in types
    assert not [name for name in types if "__" in name or name.endswith(("-Input", "-Output"))]


def test_every_type_that_another_one_names_is_there(types):
    text = json.dumps(types)
    named = {part.split('"')[0] for part in text.split("#/components/schemas/")[1:]}
    assert named <= types.keys()


def test_no_property_is_optional_because_the_server_always_sends_it(types):
    assert types["StopPlace"]["required"] == list(types["StopPlace"]["properties"])


@pytest.mark.parametrize(
    ("found", "numbers"),
    [
        (
            OpenWaters(
                waters=(
                    OpenWater(
                        type=OpenWaterType.LAKE, distance=Decimal(0), on_plot=Decimal(12), is_protected=False
                    ),
                )
            ),
            ['"distance":0', '"on_plot":12'],
        ),
        (
            Nature(
                areas=(NatureArea(type=NatureType.BOG, on_plot=Decimal(150)),),
                share=Decimal("0.5"),
                has_stream=False,
                types_nearby=(),
                has_stream_nearby=False,
            ),
            ['"on_plot":150', '"share":0.5'],
        ),
    ],
)
def test_the_page_gets_the_nature_at_a_home_as_numbers(found, numbers):
    """As text, a lake on the plot had the distance "0". The page then said that there was none."""
    sent = PartView(looked_up=datetime(2026, 1, 1, tzinfo=UTC), found=found, credit="").model_dump_json()
    assert all(one in sent for one in numbers)
    assert type(found).model_validate_json(found.model_dump_json()) == found


def test_what_an_earlier_version_stored_as_text_can_still_be_read():
    stored = '{"waters": [{"type": "lake", "distance": "0", "on_plot": "12", "is_protected": false}]}'
    assert OpenWaters.model_validate_json(stored).waters[0].distance == 0
