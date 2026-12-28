"""Registered soil contamination on the plot of a home and near it, from DKJord of Danmarks Miljøportal.

The regions register land there. "Not registered" never means clean: nobody has looked at most plots.
The meaning of F0, F1 and F2: https://www.regionh.dk/klima-og-miljoe/jordforurening
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from functools import partial
from typing import Any, NamedTuple
from urllib.parse import urlencode

from boligradar.model import Site, Soil, SoilCase, SoilNuance, SoilStatus
from boligradar.registers.base import UNEXPECTED_FORM, Answer, Found, Unavailable
from boligradar.registers.cadastre import ParcelKey, find_parcels
from boligradar.registers.datafordeler import Datafordeler
from boligradar.registers.map_service import Layer, MapService

_SOIL = "https://jord.miljoeportal.dk/geo/wfs"
_AREAS = "https://arealeditering-dist-geo.miljoeportal.dk/geoserver/wfs"
_REPORT = "https://jord.miljoeportal.dk/report/"

_SHAPE = "Fladegeometri"
_CASE = ("Lokalitetsnr", "Lokalitetsnavn", "Lokalitetsejerlavkode", "Lokalitetsmatrikler")
_LAYERS = {
    SoilStatus.SUSPECTED: Layer("DKJord:View_V1Flader", _SHAPE, _CASE),
    SoilStatus.DOCUMENTED: Layer("DKJord:View_V2Flader", _SHAPE, _CASE),
}
_NUANCES = Layer("DKJord:View_NuanceringsFlader", _SHAPE, ("Lokalitetsnr", "Nuanceringsstatus"))
_CLASSIFIED = Layer("dai:omr_klassificering", "Shape", ("Statuskode", "Ana_krkode"))
_IN_FORCE = 3  # Statuskode
_CLEAN = 1  # Ana_krkode: the municipality says that nobody has to test the soil here (Kategori 1)
_NEAR = 100  # metres


class _Area(NamedTuple):
    status: SoilStatus
    distance: float
    entry: dict[str, Any]


class SoilRegister:
    name = "DKJord"
    credit = "Jordforurening: DKJord og Danmarks Arealinformation, Danmarks Miljøportal"

    def __init__(
        self, service: Datafordeler, soil: MapService | None = None, areas: MapService | None = None
    ) -> None:
        self._service = service  # for the parcels of the plot
        self._soil = soil or MapService("DKJord", _SOIL)
        self._areas = areas or MapService("Danmarks Arealinformation", _AREAS)

    def lookup(self, questions: Sequence[Site]) -> list[Answer[Soil]]:
        return [self._find(site) for site in questions]

    def _find(self, site: Site) -> Answer[Soil]:
        land = self._service.answer(partial(find_parcels, self._service, site))
        if isinstance(land, Unavailable):
            return land
        parcels = land.value if isinstance(land, Found) else []
        areas: list[_Area] = []
        for status, layer in _LAYERS.items():
            near = self._soil.distances(layer, site.point, _NEAR)
            if isinstance(near, Unavailable):
                return near
            areas += [_Area(status, distance, entry) for distance, entry in near]
        nuances = self._soil.distances(_NUANCES, site.point, _NEAR) if areas else []
        if isinstance(nuances, Unavailable):
            return nuances
        classified = self._areas.around(_CLASSIFIED, site.point)
        if isinstance(classified, Unavailable):
            return classified
        try:
            return Found(
                Soil(
                    cases=_cases(areas, nuances, set(parcels)),
                    near=_NEAR,
                    in_classified_area=any(
                        one["Statuskode"] == _IN_FORCE and one["Ana_krkode"] != _CLEAN for one in classified
                    ),
                    report_url=_report(parcels[0]) if parcels else None,
                )
            )
        except UNEXPECTED_FORM:
            return self._soil.unreadable


def _cases(
    areas: list[_Area], nuances: list[tuple[float, dict[str, Any]]], plot: set[ParcelKey]
) -> tuple[SoilCase, ...]:
    by_number: dict[str, list[_Area]] = {}
    for area in sorted(areas, key=lambda one: one.distance):
        by_number.setdefault(area.entry["Lokalitetsnr"], []).append(area)
    # The worst of the nuances, because a case can have several.
    worst: dict[str, SoilNuance] = {}
    for _, entry in nuances:
        number, nuance = entry["Lokalitetsnr"], SoilNuance(entry["Nuanceringsstatus"].split()[0].lower())
        worst[number] = max(worst.get(number, nuance), nuance)
    return tuple(
        SoilCase(
            number=number,
            name=" ".join((found[0].entry["Lokalitetsnavn"] or "").split()),
            statuses=tuple(sorted({one.status for one in found})),
            nuance=worst.get(number),
            distance=Decimal(round(found[0].distance)),
            on_plot=any(one.distance == 0 or plot & _parcels_of(one.entry) for one in found),
        )
        for number, found in by_number.items()
    )


def _parcels_of(entry: dict[str, Any]) -> set[ParcelKey]:
    """An area names the parcels of one district only, and some areas name none."""
    district, numbers = entry["Lokalitetsejerlavkode"], entry["Lokalitetsmatrikler"]
    if not (district and numbers):
        return set()
    return {ParcelKey(district, number.strip()) for number in numbers.split(";")}


def _report(parcel: ParcelKey) -> str:
    return f"{_REPORT}?{urlencode({'elav': parcel.district, 'matrnr': parcel.number})}"
