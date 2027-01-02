"""The overlays of the map, drawn from invented tiles and shapes. No test asks a real service."""

import time
from io import BytesIO
from typing import Any

import httpx2
import pytest
from PIL import Image
from tests.registers.map_answers import square

from boligradar.registers.base import Unavailable
from boligradar.registers.coordinates import to_metres
from boligradar.registers.courier import Courier
from boligradar.registers.dataforsyningen import Dataforsyningen
from boligradar.registers.map_service import MapService
from boligradar.registers.overlays import _NOISE_LAYERS, AERIAL, FLOODING, NATURE, NOISE, SOIL, Overlays

SIXTY_DB = (253, 151, 0)  # the colour of the step of 60 dB, as the source draws it
NOISE_TILE = (15, 17312, 10178)  # over Aarhus
NOISE_PIECES = {(1108, 673), (1109, 673), (1110, 673), (1108, 674), (1109, 674), (1110, 674)}
SHAPES_TILE = (13, 4328, 2544)  # over Aarhus, about 2.7 km wide


def _picture(colour, alpha=179):
    out = BytesIO()
    Image.new("RGBA", (256, 256), (*colour, alpha)).save(out, format="PNG")
    return out.getvalue()


class _NoisePictures:
    """Stands in for the WMTS of the noise map, and keeps the questions that it got."""

    def __init__(self) -> None:
        self.asked: list[dict[str, str]] = []
        self.broken = False
        self.courier = Courier(
            "The noise map", "https://noise.example/wmts", httpx2.MockTransport(self._answer)
        )

    def _answer(self, request: httpx2.Request) -> httpx2.Response:
        self.asked.append(dict(request.url.params))
        if self.broken:
            return httpx2.Response(500)
        return httpx2.Response(200, content=_picture(SIXTY_DB))


class _Wfs:
    """Stands in for one WFS service, with the objects of each layer and the questions kept."""

    def __init__(self, **layers) -> None:
        self.layers = layers
        self.asked: list[dict[str, str]] = []
        self.broken = False
        self.service = MapService("Testkort", "https://map.example/wfs", httpx2.MockTransport(self._answer))

    def _answer(self, request: httpx2.Request) -> httpx2.Response:
        question = dict(request.url.params)
        self.asked.append(question)
        if self.broken:
            return httpx2.Response(500)
        objects = self.layers.get(question["typeNames"].partition(":")[2], [])
        if callable(objects):
            objects = objects(question)
        features = [
            {
                "properties": {name: value for name, value in one.items() if name != "geometry"},
                "geometry": one.get("geometry"),
            }
            for one in objects
        ]
        return httpx2.Response(200, json={"features": features})


class _Aerial:
    """Stands in for Dataforsyningen, whose token always works."""

    def __init__(self, token: str | None = "a-token") -> None:
        self.asked: list[httpx2.Request] = []
        self.service = Dataforsyningen(lambda: token, httpx2.MockTransport(self._answer))

    def _answer(self, request: httpx2.Request) -> httpx2.Response:
        self.asked.append(request)
        if dict(request.url.params)["request"] == "GetCapabilities":
            return httpx2.Response(200, text="<Capabilities/>")
        out = BytesIO()
        Image.new("RGB", (256, 256), (30, 120, 60)).save(out, format="JPEG")
        return httpx2.Response(200, content=out.getvalue())


def _soil_area(number: str, name: str, matrikler: str | None) -> dict[str, Any]:
    return {
        "Lokalitetsnr": number,
        "Lokalitetsnavn": name,
        "Lokalitetsejerlavkode": 2000101,
        "Lokalitetsmatrikler": matrikler,
        "geometry": square(0),
    }


def _line(east_by: int, size: int = 20) -> dict[str, Any]:
    east, north = to_metres(10.2030, 56.1525)
    return {
        "type": "LineString",
        "coordinates": [[east + east_by, north], [east + east_by + size, north]],
    }


def _ring_of(geometry) -> list[tuple[float, float]]:
    """The first ring of a shape, as the register sent it."""
    ring: list[tuple[float, float]] = geometry["coordinates"][0][0]
    return ring


def _shapes(overlays: Overlays, id: str, *tile: int) -> dict[str, Any]:
    """The shapes of one tile, which the tests always get from an invented service."""
    answer = overlays.shapes(id, *tile)
    assert isinstance(answer, dict)
    return answer


def _metres_of(feature) -> list[tuple[float, float]]:
    """The first ring of a feature of the page, back in the coordinates of the registers."""
    return [to_metres(longitude, latitude) for longitude, latitude in _ring_of(feature["geometry"])]


def test_the_noise_tile_is_drawn_from_the_pictures_of_the_source(tmp_path):
    pictures = _NoisePictures()
    overlays = Overlays(tmp_path, noise=pictures.courier)
    answer = overlays.tile(NOISE, *NOISE_TILE)
    assert answer is not None
    assert not isinstance(answer, Unavailable)
    media_type, content = answer
    assert media_type == "image/png"
    drawn = Image.open(BytesIO(content)).convert("RGBA")
    assert drawn.size == (256, 256)
    # The colour of the source, kept as it is. The page decides how much shows through.
    assert drawn.getpixel((128, 128)) == (*SIXTY_DB, 255)
    assert {(int(one["tilecol"]), int(one["tilerow"])) for one in pictures.asked} == NOISE_PIECES
    assert {one["layer"] for one in pictures.asked} == {f"theme-{one}" for one in _NOISE_LAYERS}
    assert all(one["tilematrix"] == "L10" for one in pictures.asked)


def test_the_second_noise_tile_comes_from_the_copy_on_this_computer(tmp_path):
    pictures = _NoisePictures()
    overlays = Overlays(tmp_path, noise=pictures.courier)
    answer = overlays.tile(NOISE, *NOISE_TILE)
    asked = len(pictures.asked)
    assert overlays.tile(NOISE, *NOISE_TILE) == answer
    assert len(pictures.asked) == asked  # Every picture was already there.


def test_a_noise_map_that_does_not_answer_is_not_kept_as_silence(tmp_path):
    pictures = _NoisePictures()
    overlays = Overlays(tmp_path, noise=pictures.courier)
    pictures.broken = True
    answer = overlays.tile(NOISE, *NOISE_TILE)
    assert isinstance(answer, Unavailable)
    assert not (tmp_path / "tiles").exists()


def test_a_farther_noise_tile_uses_a_coarser_picture_of_the_source(tmp_path):
    pictures = _NoisePictures()
    overlays = Overlays(tmp_path, noise=pictures.courier)
    assert overlays.tile(NOISE, 13, *SHAPES_TILE[1:]) is not None
    assert {one["tilematrix"] for one in pictures.asked} == {"L08"}


def test_a_tile_outside_the_map_of_denmark_has_nothing(tmp_path):
    pictures = _NoisePictures()
    overlays = Overlays(tmp_path, noise=pictures.courier)
    assert overlays.tile(NOISE, 8, 100, 100) is None
    assert pictures.asked == []


def test_the_legend_of_noise_shows_the_steps_in_the_colours_of_the_source(tmp_path):
    overlays = Overlays(tmp_path)
    (noise,) = [one for one in overlays.view() if one.id == NOISE]
    assert dict(noise.legend) == {
        "55": "#fdfd00",
        "60": "#fd9700",
        "65": "#fd3100",
        "70": "#9731ca",
        "75": "#0065fd",
    }
    assert noise.credit == "Støj: Støjkortlægning 2022, Miljøstyrelsen"


def test_aerial_photos_need_a_token_that_works(tmp_path):
    aerial = _Aerial()
    overlays = Overlays(tmp_path, aerial=aerial.service)
    assert [one.id for one in overlays.view()] == [NOISE, SOIL, FLOODING, NATURE, AERIAL]
    answer = overlays.tile(AERIAL, *NOISE_TILE)
    assert answer is not None
    assert not isinstance(answer, Unavailable)
    media_type, content = answer
    assert media_type == "image/jpeg"
    drawn = Image.open(BytesIO(content)).convert("RGB")
    assert drawn.getpixel((128, 128)) == pytest.approx((30, 120, 60), abs=3)  # a drawing, not a copy
    question = dict(aerial.asked[-1].url.params)  # the first question said that the token works
    assert question["tilematrixset"] == "View1"
    assert question["tilematrix"] == "L10"


def test_without_a_working_token_there_is_no_aerial_overlay(tmp_path):
    for token in (None, "a-token"):

        def answer(request: httpx2.Request) -> httpx2.Response:
            return httpx2.Response(401)

        aerial = Dataforsyningen(lambda: token, httpx2.MockTransport(answer))  # noqa: B023
        overlays = Overlays(tmp_path, aerial=aerial)
        assert [one.id for one in overlays.view()] == [NOISE, SOIL, FLOODING, NATURE]


def test_soil_shapes_come_with_their_mark_and_the_report_of_dkjord(tmp_path):
    soil = _Wfs(
        View_V1Flader=[_soil_area("101-001", " Fyldstation ", "1a;2b")],
        View_V2Flader=[_soil_area("102-002", "Værksted", None)],
    )
    overlays = Overlays(tmp_path, soil=soil.service)
    answer = _shapes(overlays, SOIL, *SHAPES_TILE)
    assert answer["type"] == "FeatureCollection"
    first, second = answer["features"]
    assert first["properties"] == {
        "status": "suspected",
        "number": "101-001",
        "name": "Fyldstation",
        "report_url": "https://jord.miljoeportal.dk/report/?elav=2000101&matrnr=1a",
    }
    assert second["properties"] == {
        "status": "documented",
        "number": "102-002",
        "name": "Værksted",
        "report_url": None,
    }
    assert _metres_of(first) == _ring_of(square(0))
    assert all("BBOX" in one["cql_filter"] for one in soil.asked)


def test_flooding_shapes_come_from_both_layers(tmp_path):
    klima = _Wfs(
        lavningermedattributter=[
            {"maxdybde_m": 1.2, "opfyld_mm": 45, "areal_m2": 3000, "geometry": square(20)}
        ]
    )
    plans = _Wfs(theme_pdk_oversvoemerosion_vedtaget=[{"omraadekode": 1165001, "geometry": square(40)}])
    overlays = Overlays(tmp_path, klima=klima.service, plans=plans.service)
    answer = _shapes(overlays, FLOODING, *SHAPES_TILE)
    hollow, marked = answer["features"]
    assert hollow["properties"] == {"kind": "hollow", "depth": 1.2, "rain": 45, "area": 3000}
    assert marked["properties"] == {"kind": "flood"}


def test_nature_shapes_show_only_what_holds_in_force(tmp_path):
    areas = _Wfs(
        bes_naturtyper=[
            {"Objekt_id": "a", "Natyp_kode": 1, "Statuskode": 3, "geometry": square(0)},
            {"Objekt_id": "b", "Natyp_kode": 99, "Statuskode": 3, "geometry": square(20)},
            {"Objekt_id": "c", "Natyp_kode": 6, "Statuskode": 1, "geometry": square(40)},
        ],
        bes_vandloeb=[
            {"Statuskode": 3, "geometry": _line(60)},
            {"Statuskode": 1, "geometry": _line(80)},
        ],
    )
    overlays = Overlays(tmp_path, areas=areas.service)
    answer = _shapes(overlays, NATURE, *SHAPES_TILE)
    assert [one["properties"]["type"] for one in answer["features"]] == ["meadow", "unknown", "stream"]


def test_a_box_with_too_many_objects_is_asked_in_smaller_boxes(tmp_path):
    # The whole box is the only one that holds both its west and its east side.
    whole = _soil_area("101-001", "Fyldstation", "1a")

    def whole_box(question):
        sides = "574219.4" in question["cql_filter"] and "576996.8" in question["cql_filter"]
        return [whole] * 1000 if sides else [whole]

    soil = _Wfs(View_V1Flader=whole_box, View_V2Flader=[])
    overlays = Overlays(tmp_path, soil=soil.service)
    answer = _shapes(overlays, SOIL, *SHAPES_TILE)
    assert len(answer["features"]) == 4  # four smaller boxes, one area each
    v1 = [one for one in soil.asked if one["typeNames"].endswith("V1Flader")]
    assert len(v1) == 5  # the whole box, which the service refused, and the four parts


def test_shapes_are_asked_again_after_a_week_and_offline_keeps_the_copy(tmp_path):
    soil = _Wfs(View_V1Flader=[_soil_area("101-001", "Fyldstation", "1a")], View_V2Flader=[])
    clock = {"now": time.time()}  # the clock of the computer, so that it matches the files
    overlays = Overlays(tmp_path, soil=soil.service, clock=lambda: clock["now"])
    answer = overlays.shapes(SOIL, *SHAPES_TILE)
    asked = len(soil.asked)
    overlays.shapes(SOIL, *SHAPES_TILE)
    assert len(soil.asked) == asked  # The copy is fresh.
    clock["now"] += 8 * 24 * 3600
    soil.broken = True
    assert overlays.shapes(SOIL, *SHAPES_TILE) == answer  # The copy stays when nobody answers.
    assert len(soil.asked) > asked  # Both layers were tried again, with the retries of the service.


def test_the_shapes_are_asked_about_the_zoom_of_the_overlay(tmp_path):
    overlays = Overlays(tmp_path)
    answer = overlays.shapes(SOIL, 12, 4328, 2544)
    assert isinstance(answer, Unavailable)
