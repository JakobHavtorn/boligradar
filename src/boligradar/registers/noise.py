"""The noise at a home, from the noise map of 2022 of Miljøstyrelsen, which is a set of pictures.

The map with levels in text (WFS) is still that of 2017. So this reads the colours of the pictures of 2022.
Roads and railways are from Nord2000, 1.5 m above the ground. The Danish limits are for that method.
What the map covers, and the limits:
https://mst.dk/erhverv/rent-miljoe-og-sikker-forsyning/stoej/kortlaegning-af-stoej
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from functools import lru_cache
from io import BytesIO
from typing import NamedTuple

from PIL import Image

from boligradar.model import Noise, NoiseLevel, Point, Site
from boligradar.registers.base import Answer, Found, Unavailable
from boligradar.registers.coordinates import to_metres
from boligradar.registers.courier import Courier

_TILES = "https://tilecache2-miljoegis.mim.dk/gwc/service/wmts"

# The colour of each step of 5 dB. The number is the lowest level of the step, and the last step has no end.
_COLOURS = {
    (151, 253, 0): 50,  # only at night
    (253, 253, 0): 55,
    (253, 151, 0): 60,
    (253, 49, 0): 65,
    (151, 49, 202): 70,
    (0, 101, 253): 75,
}
_SAME = (
    12  # how much a colour can differ, over its three parts. The edge between two steps mixes their colours.
)
_VISIBLE = 128  # the least opacity of a step. The rim of an area fades out.

# The pictures of level 10 have 1.6 m per pixel. Closer ones take the service very long.
_LEVEL, _METRES, _PIXELS = "L10", 1.6, 256
_WEST, _NORTH = 120_000, 6_500_000
# The map has no level inside a building, and the point of an address can be there. So the loudest spot within
# this distance counts, in metres. It is outside, at the wall.
_AROUND = 10
_NEARBY = 50  # The model promises this distance. A garden can be there, or a railway behind a barrier.
# In a mapped town every road of importance is in the map, so there is one in this range, in metres.
_TOWN_ROAD_WITHIN = 150

# Roads by who mapped them: all roads of the large towns, the large roads, and the bridges.
_TOWN_ROADS = "dk_noise2022_vej"
_ROADS = (_TOWN_ROADS, "dk_noise2022_stoerre_veje", "dk_noise2022_sogb_veje")
_RAILWAYS = ("dk_noise2022_jernbane", "dk_noise2022_mll_bane", "dk_noise2022_sogb_bane")
# Copenhagen Airport is the only one in the map. This picture is from the method of the EU, 4 m up.
_AIRPORT_BY_DAY, _AIRPORT_AT_NIGHT = "eu-2022-noisedataarea-e1", "eu-2022-noisedataarea-e2"

# The municipalities around Copenhagen where the map has all roads.
_WHOLE_TOWNS = frozenset(
    ["101", "147", "151", "153", "157", "159", "161", "163", "165", "167", "173", "175", "185", "187"]
)


class _Tile(NamedTuple):
    layer: str
    row: int
    column: int


class _NoPicture(Exception):
    def __init__(self, reason: Unavailable) -> None:
        self.reason = reason


class NoiseRegister:
    name = "Støjkortet"
    credit = "Støj: Støjkortlægning 2022, Miljøstyrelsen"

    def __init__(self, tiles: Courier | None = None) -> None:
        self._tiles = tiles or Courier("The noise map", _TILES)
        self._picture = lru_cache(maxsize=64)(self._load)  # Neighbours share their pictures.

    def lookup(self, questions: Sequence[Site]) -> list[Answer[Noise]]:
        return [self._find(site) for site in questions]

    def _find(self, site: Site) -> Answer[Noise]:
        try:
            town_road = self._loudest(f"{_TOWN_ROADS}_1_5m", site.point, _TOWN_ROAD_WITHIN)
            return Found(
                Noise(
                    road=self._level(site.point, _by_day(_ROADS), _at_night(_ROADS)),
                    all_roads_mapped=site.municipality in _WHOLE_TOWNS or town_road is not None,
                    rail=self._level(site.point, _by_day(_RAILWAYS), _at_night(_RAILWAYS)),
                    airport=self._level(site.point, [_AIRPORT_BY_DAY], [_AIRPORT_AT_NIGHT]),
                )
            )
        except _NoPicture as fault:
            return fault.reason

    def _level(self, point: Point, by_day: list[str], at_night: list[str]) -> NoiseLevel:
        # The map of the night starts at 50 dB, and that of the day at 55 dB. So a home can be in the first only.
        return NoiseLevel(
            day=self._loudest_of(by_day, point, _AROUND),
            night=self._loudest_of(at_night, point, _AROUND),
            nearby=self._loudest_of(by_day, point, _NEARBY),
        )

    def _loudest_of(self, layers: list[str], point: Point, metres: int) -> int | None:
        return max(filter(None, (self._loudest(layer, point, metres) for layer in layers)), default=None)

    def _loudest(self, layer: str, point: Point, metres: int) -> int | None:
        """The highest step within a distance of the point. None is below the lowest step of the map."""
        strange, loudest = False, None
        for tile, x, y in _pixels(layer, point, metres):
            red, green, blue, opacity = self._picture(tile)[y * _PIXELS + x]
            if opacity < _VISIBLE:
                continue
            level = _step((red, green, blue))
            strange = strange or level is None
            loudest = max(loudest or 0, level) if level else loudest
        if strange and loudest is None:  # Mixed colours always lie beside a step of the map.
            raise _NoPicture(self._tiles.unreadable)
        return loudest

    def _load(self, tile: _Tile) -> list[tuple[int, int, int, int]]:
        reply = self._tiles.ask(
            {
                "service": "WMTS",
                "version": "1.0.0",
                "request": "GetTile",
                "layer": f"theme-{tile.layer}",
                "style": "",
                "tilematrixset": "EPSG:25832",
                "tilematrix": _LEVEL,
                "tilerow": str(tile.row),
                "tilecol": str(tile.column),
                "format": "image/png",
            }
        )
        if isinstance(reply, Unavailable):
            raise _NoPicture(reply)
        try:
            picture = Image.open(BytesIO(reply.content), formats=["PNG"]).convert("RGBA")
        except (OSError, SyntaxError, ValueError) as fault:
            raise _NoPicture(self._tiles.unreadable) from fault
        if picture.size != (_PIXELS, _PIXELS):
            raise _NoPicture(self._tiles.unreadable)
        data = picture.tobytes()
        return [(data[i], data[i + 1], data[i + 2], data[i + 3]) for i in range(0, len(data), 4)]


def _by_day(layers: Sequence[str]) -> list[str]:
    return [f"{layer}_1_5m" for layer in layers]


def _at_night(layers: Sequence[str]) -> list[str]:
    return [f"{layer}_nat_1_5m" for layer in layers]


def _pixels(layer: str, point: Point, metres: int) -> Iterator[tuple[_Tile, int, int]]:
    """The pixels within a distance of the point, with the picture that each is in."""
    east, north = to_metres(*point)
    x, y = int((east - _WEST) / _METRES), int((_NORTH - north) / _METRES)
    reach = round(metres / _METRES)
    for down in range(-reach, reach + 1):
        for along in range(-reach, reach + 1):
            if down * down + along * along <= reach * reach:
                row, pixel_y = divmod(y + down, _PIXELS)
                column, pixel_x = divmod(x + along, _PIXELS)
                yield _Tile(layer, row, column), pixel_x, pixel_y


def _step(colour: tuple[int, int, int]) -> int | None:
    """None for a mix of two colours, or for a colour that the map did not have before."""
    for known, level in _COLOURS.items():
        if sum(abs(a - b) for a, b in zip(colour, known, strict=True)) <= _SAME:
            return level
    return None
