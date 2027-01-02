"""Red flags: warnings that good points elsewhere must not hide. They never change the score."""

from __future__ import annotations

from decimal import Decimal
from typing import NamedTuple

from boligradar.documents import DOCUMENT_TYPES
from boligradar.model import Hollow, Home, Sentence, SoilStatus, TextKey, WaterThreat, danish, sentence

# When a hollow counts. The limits are our own, because no authority has one: a cloudburst of 100 mm is rare
# but has happened, and shallow water seldom reaches the floor of a house.
MOST_RAIN = Decimal(100)  # millimetres
LEAST_DEPTH = Decimal("0.3")  # metres


# From which step of the noise map we warn, in dB over a day (Lden). Each is the first step above the limit of
# Miljøstyrelsen for homes: 58 dB for roads, 64 dB for railways and 55 dB for airports. For roads the step
# that starts at 60 dB is so common in towns that a warning would say little, and the spec has 65 dB.
# https://mst.dk/erhverv/rent-miljoe-og-sikker-forsyning/stoej/kortlaegning-af-stoej
LOUD_ROAD, LOUD_RAILWAY, LOUD_AIRPORT = 65, 65, 55


class RedFlag(NamedTuple):
    key: str
    label: Sentence
    reason: tuple[Sentence, ...]  # the page joins the parts of the reason with a space


def red_flags(home: Home) -> list[RedFlag]:
    """What we know to warn about. An empty list can also mean that nothing has been checked."""
    about = (_about_reports, _about_buildings, _about_water, _about_soil, _about_noise)
    return [flag for flags in about for flag in flags(home)]


def _about_reports(home: Home) -> list[RedFlag]:
    parts: dict[TextKey, list[str]] = {}
    for document in home.current_documents:
        type_ = DOCUMENT_TYPES[document.kind]
        found = [
            f"{one.about} (page {one.page})"
            for one in (document.reading.findings if document.reading else ())
            if (grade := type_.grade(one.grade)) and grade.is_most_serious
        ]
        if found:
            parts.setdefault(type_.remarks_key, []).extend(found)
    if not parts:
        return []
    reasons = [sentence(key, str(len(names)), ", ".join(names)) for key, names in parts.items()]
    return [RedFlag("remarks", sentence(TextKey.FLAG_REMARKS), tuple(reasons))]


def _about_buildings(home: Home) -> list[RedFlag]:
    buildings = home.surroundings.buildings
    if not (buildings and buildings.found and buildings.found.main.can_have_asbestos_roof):
        return []
    return [
        RedFlag(
            "asbestos",
            sentence(TextKey.FLAG_ASBESTOS),
            (sentence(TextKey.FLAG_ASBESTOS_REASON),),
        )
    ]


def _about_water(home: Home) -> list[RedFlag]:
    water = home.surroundings.water
    if water is None or water.found is None:
        return []
    flags = []
    if WaterThreat.FLOOD in water.found.threats:
        flags.append(RedFlag("flood", sentence(TextKey.FLAG_FLOOD), (sentence(TextKey.FLAG_FLOOD_REASON),)))
    if WaterThreat.EROSION in water.found.threats:
        flags.append(
            RedFlag("erosion", sentence(TextKey.FLAG_EROSION), (sentence(TextKey.FLAG_EROSION_REASON),))
        )
    hollow = water.found.hollow
    if hollow and _counts(hollow):
        flags.append(
            RedFlag(
                "hollow",
                sentence(TextKey.FLAG_HOLLOW),
                (
                    sentence(
                        TextKey.FLAG_HOLLOW_REASON,
                        danish(hollow.depth * 100),
                        danish(hollow.rain),
                    ),
                ),
            )
        )
    return flags


def _about_soil(home: Home) -> list[RedFlag]:
    soil = home.surroundings.soil
    on_plot = [one for one in soil.found.cases if one.on_plot] if soil and soil.found else []
    if any(SoilStatus.DOCUMENTED in one.statuses for one in on_plot):
        return [
            RedFlag(
                "soil",
                sentence(TextKey.FLAG_SOIL_DOCUMENTED),
                (sentence(TextKey.FLAG_SOIL_DOCUMENTED_REASON),),
            )
        ]
    if on_plot:
        return [
            RedFlag(
                "soil",
                sentence(TextKey.FLAG_SOIL_SUSPECTED),
                (sentence(TextKey.FLAG_SOIL_SUSPECTED_REASON),),
            )
        ]
    return []


def _about_noise(home: Home) -> list[RedFlag]:
    noise = home.surroundings.noise
    if noise is None or noise.found is None:
        return []
    sources = [
        (TextKey.FLAG_NOISE_ROADS, noise.found.road, LOUD_ROAD),
        (TextKey.FLAG_NOISE_RAILWAYS, noise.found.rail, LOUD_RAILWAY),
        (TextKey.FLAG_NOISE_AIRPORT, noise.found.airport, LOUD_AIRPORT),
    ]
    loud = [
        sentence(key, str(level.day), str(least))
        for key, level, least in sources
        if level.day is not None and level.day >= least
    ]
    return [RedFlag("noise", sentence(TextKey.FLAG_NOISE), tuple(loud))] if loud else []


def _counts(hollow: Hollow) -> bool:
    return hollow.rain <= MOST_RAIN and hollow.depth >= LEAST_DEPTH
