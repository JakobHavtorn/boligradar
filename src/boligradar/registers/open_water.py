"""Lakes and streams on the plot of a home and near it, protected or not.

GeoDanmark, the detailed map of the state and the municipalities, has water also when no law protects it. The
map of protected nature has some that GeoDanmark lacks, so both count. Small garden ponds are on neither.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from functools import partial
from typing import Any, NamedTuple

import shapely

from boligradar.model import NatureType, OpenWater, OpenWaters, OpenWaterType, Site
from boligradar.registers.base import Answer, Found, Unavailable
from boligradar.registers.cadastre import find_outline
from boligradar.registers.datafordeler import Datafordeler
from boligradar.registers.map_service import MapService
from boligradar.registers.nature import AT_THE_EDGE, LEAST, NEARBY, Protected, ProtectedNature, boxes_around

_IN_USE = "Anlagt"  # status. The others are planned or gone.
_OPEN = "Almindelig"  # vandloebstype. The others run in a pipe or through a lake.
# The two maps draw the middle of the same stream up to this many metres apart.
_SAME_STREAM = 10
_TOUCHES = 0.5  # metres around a line, so that two pieces of a stream touch


class _Mapped(NamedTuple):
    """What GeoDanmark has in the boxes around a plot."""

    plot: shapely.Geometry
    lakes: list[shapely.Geometry]
    open_streams: list[shapely.Geometry]
    other_streams: list[shapely.Geometry]  # in a pipe or through a lake


class OpenWaterRegister:
    name = "GeoDanmark"
    credit = "Søer og vandløb: GeoDanmark, Klimadatastyrelsen og kommunerne, og Danmarks Arealinformation"

    def __init__(self, service: Datafordeler, areas: MapService | None = None) -> None:
        self._service = service
        self._protected = ProtectedNature(areas)

    def lookup(self, questions: Sequence[Site]) -> list[Answer[OpenWaters]]:
        return [self._find(site) for site in questions]

    def _find(self, site: Site) -> Answer[OpenWaters]:
        """`NotFound` when the cadastre has no land for the home."""
        mapped = self._service.answer(partial(self._read_map, site))
        if not isinstance(mapped, Found):
            return mapped
        protected = self._protected.around(mapped.value.plot)
        if isinstance(protected, Unavailable):
            return protected
        waters = [*_lakes(mapped.value, protected), *_streams(mapped.value, protected)]
        return Found(OpenWaters(waters=tuple(sorted(waters, key=lambda one: (one.distance, -one.on_plot)))))

    def _read_map(self, site: Site) -> _Mapped | None:
        plot = find_outline(self._service, site)
        if plot is None:
            return None
        streams = self._in_use("GEODKV_Vandloebsmidte", "vandloebstype", plot)
        return _Mapped(
            plot,
            [shape for shape, _ in self._in_use("GEODKV_Soe", "", plot)],
            [line for line, entry in streams if entry["vandloebstype"] == _OPEN],
            [line for line, entry in streams if entry["vandloebstype"] != _OPEN],
        )

    def _in_use(
        self, entity: str, columns: str, plot: shapely.Geometry
    ) -> list[tuple[shapely.Geometry, dict[str, Any]]]:
        """The objects in the boxes around a plot, each one once. Raises `NoAnswer`."""
        found = {
            entry["id_lokalId"]: entry
            for box in boxes_around(plot)
            for entry in self._service.touching(
                entity, f"id_lokalId status {columns} geometri {{wkt}}", shapely.box(*box).wkt
            )
            if entry["status"] == _IN_USE
        }
        # The heights in the shapes are of no use here.
        return [
            (shapely.make_valid(shapely.force_2d(shapely.from_wkt(entry["geometri"]["wkt"]))), entry)
            for entry in found.values()
        ]


def _lakes(mapped: _Mapped, protected: Protected) -> list[OpenWater]:
    registered = [shape for type_, shape in protected.areas if type_ is NatureType.LAKE]
    everywhere = shapely.union_all(registered)
    on_map = shapely.union_all(mapped.lakes)
    only_registered = [shape for shape in registered if shape.intersection(on_map).area < LEAST]
    lakes = [(shape, shape.intersection(everywhere).area >= LEAST) for shape in mapped.lakes]
    return [
        _lake(mapped.plot, shape, is_protected)
        for shape, is_protected in [*lakes, *((shape, True) for shape in only_registered)]
        if shape.distance(mapped.plot) <= NEARBY
    ]


def _lake(plot: shapely.Geometry, shape: shapely.Geometry, is_protected: bool) -> OpenWater:
    area = shape.intersection(plot).area
    # The edge of a lake of the neighbour can reach a little over the edge of the plot.
    is_on_plot = area >= LEAST
    return OpenWater(
        type=OpenWaterType.LAKE,
        distance=Decimal(0 if is_on_plot else max(1, round(shape.distance(plot)))),
        on_plot=Decimal(round(area) if is_on_plot else 0),
        is_protected=is_protected,
    )


def _streams(mapped: _Mapped, protected: Protected) -> list[OpenWater]:
    """Each stream near the plot, with the distance to its nearest part.

    The maps draw a stream in many pieces. Those that touch, and have the same protection, count as one.
    """
    surroundings = mapped.plot.buffer(NEARBY)
    near = [line for one in mapped.open_streams if (line := one.intersection(surroundings)).length]
    registered = [line for one in protected.streams if (line := one.intersection(surroundings)).length]
    # A protected stream that GeoDanmark has in a pipe is not to be seen here.
    known = [*mapped.open_streams, *mapped.other_streams]
    by_protection = {
        True: [line for line in near if _runs_along(line, registered)]
        + [line for line in registered if not _runs_along(line, known)],
        False: [line for line in near if not _runs_along(line, registered)],
    }
    return [
        OpenWater(
            type=OpenWaterType.STREAM,
            distance=Decimal(0 if distance <= AT_THE_EDGE else round(distance)),
            on_plot=Decimal(0),
            is_protected=is_protected,
        )
        for is_protected, lines in by_protection.items()
        for stream in _joined(lines)
        for distance in [min(line.distance(mapped.plot) for line in stream)]
    ]


def _joined(lines: list[shapely.Geometry]) -> list[list[shapely.Geometry]]:
    """The pieces of each stream."""
    streams = shapely.get_parts(shapely.union_all([line.buffer(_TOUCHES) for line in lines]))
    return [[line for line in lines if line.intersects(one)] for one in streams if not one.is_empty]


def _runs_along(line: shapely.Geometry, others: list[shapely.Geometry]) -> bool:
    """Whether more than half of a line lies close to the others."""
    close = shapely.union_all(others).buffer(_SAME_STREAM)
    return bool(line.intersection(close).length > line.length / 2)
