"""Protected lakes, streams and other nature on the plot of a home and near it, from Danmarks
Miljøportal.

The municipalities register it for § 3 of the law on nature protection. The register is a guide: nature can be
protected without being in it, and small ponds and ditches are not protected. So "not registered" never means
that there is none.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from decimal import Decimal
from functools import partial
from typing import NamedTuple

import shapely

from boligradar.model import Nature, NatureArea, NatureType, Site
from boligradar.registers.base import UNEXPECTED_FORM, Answer, Found, Unavailable
from boligradar.registers.cadastre import find_outline
from boligradar.registers.datafordeler import Datafordeler
from boligradar.registers.map_service import Box, Layer, MapService

_AREAS = "https://arealeditering-dist-geo.miljoeportal.dk/geoserver/wfs"
_NATURE = Layer("dai:bes_naturtyper", "Shape", ("Objekt_id", "Natyp_kode", "Statuskode"))
_STREAMS = Layer("dai:bes_vandloeb", "Shape", ("Statuskode",))
_IN_FORCE = 3  # Statuskode. The others are proposals, and entries without a status.
_TYPES = {  # by Natyp_kode
    1: NatureType.MEADOW,
    2: NatureType.HEATH,
    3: NatureType.BOG,
    4: NatureType.GRASSLAND,
    5: NatureType.SALT_MEADOW,
    6: NatureType.LAKE,
}
# Both maps are drawn by hand, so the shapes of a neighbour can reach a little over the edge of the plot.
LEAST = 10  # m² on the plot, or near it, for an area to count
# A stream is drawn as its middle, and it is often the border between two plots.
AT_THE_EDGE = 5  # metres
NEARBY = 100  # metres from the plot


class Protected(NamedTuple):
    areas: list[tuple[NatureType, shapely.Geometry]]
    streams: list[shapely.Geometry]


class ProtectedNature:
    """The two maps of protected nature."""

    def __init__(self, service: MapService | None = None) -> None:
        self._service = service or MapService(NatureRegister.name, _AREAS)

    def around(self, plot: shapely.Geometry) -> Protected | Unavailable:
        """What is in force in the boxes around a plot, so also some things that lie farther away."""
        boxes = boxes_around(plot)
        areas = self._service.in_boxes(_NATURE, boxes)
        if isinstance(areas, Unavailable):
            return areas
        streams = self._service.in_boxes(_STREAMS, boxes)
        if isinstance(streams, Unavailable):
            return streams
        try:
            # An area that touches two boxes comes twice, so its ID keeps one.
            in_force = {
                entry["Objekt_id"]: (_TYPES.get(entry["Natyp_kode"], NatureType.UNKNOWN), shape)
                for shape, entry in areas
                if entry["Statuskode"] == _IN_FORCE
            }
            lines = [line for line, entry in streams if entry["Statuskode"] == _IN_FORCE]
        except UNEXPECTED_FORM:
            return self._service.unreadable
        return Protected(list(in_force.values()), lines)


class NatureRegister:
    name = "Danmarks Arealinformation"
    credit = "Beskyttet natur: Danmarks Arealinformation, Danmarks Miljøportal"

    def __init__(self, service: Datafordeler, areas: MapService | None = None) -> None:
        self._service = service  # for the outline of the plot
        self._protected = ProtectedNature(areas)

    def lookup(self, questions: Sequence[Site]) -> list[Answer[Nature]]:
        return [self._find(site) for site in questions]

    def _find(self, site: Site) -> Answer[Nature]:
        """`NotFound` when the cadastre has no land for the home."""
        outline = self._service.answer(partial(find_outline, self._service, site))
        if not isinstance(outline, Found):
            return outline
        protected = self._protected.around(outline.value)
        if isinstance(protected, Unavailable):
            return protected
        return Found(_nature(outline.value, protected))


def boxes_around(plot: shapely.Geometry) -> list[Box]:
    """Boxes that hold everything within `NEARBY` of the plot. Parcels close to each other share one."""
    return [part.bounds for part in shapely.get_parts(plot.buffer(NEARBY))]


def _nature(plot: shapely.Geometry, protected: Protected) -> Nature:
    on_plot = _parts_in(plot, protected.areas)
    edge, surroundings = plot.buffer(AT_THE_EDGE), plot.buffer(NEARBY)
    covered = shapely.union_all([part for _, part in on_plot]).area / plot.area * 100
    return Nature(
        areas=tuple(NatureArea(type=type_, on_plot=Decimal(round(part.area))) for type_, part in on_plot),
        share=Decimal(max(1, round(covered))) if on_plot else Decimal(0),
        has_stream=any(edge.intersects(line) for line in protected.streams),
        types_nearby=tuple(dict.fromkeys(type_ for type_, _ in _parts_in(surroundings, protected.areas))),
        has_stream_nearby=any(surroundings.intersects(line) for line in protected.streams),
    )


def _parts_in(
    place: shapely.Geometry, areas: Iterable[tuple[NatureType, shapely.Geometry]]
) -> list[tuple[NatureType, shapely.Geometry]]:
    """What lies in the place, the largest first."""
    parts = [(type_, shape.intersection(place)) for type_, shape in areas]
    return sorted((one for one in parts if one[1].area >= LEAST), key=lambda one: one[1].area, reverse=True)
