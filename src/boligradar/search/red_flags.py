"""Red flags: warnings that good points elsewhere must not hide. They never change the score."""

from __future__ import annotations

from decimal import Decimal
from typing import NamedTuple

from boligradar.documents import DOCUMENT_TYPES
from boligradar.model import Hollow, Home, SoilStatus, WaterThreat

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
    label: str
    reason: str


def red_flags(home: Home) -> list[RedFlag]:
    """What we know to warn about. An empty list can also mean that nothing has been checked."""
    about = (_about_reports, _about_buildings, _about_water, _about_soil, _about_noise)
    return [flag for flags in about for flag in flags(home)]


def _about_reports(home: Home) -> list[RedFlag]:
    reasons = []
    for document in home.current_documents:
        type_ = DOCUMENT_TYPES[document.kind]
        found = [
            f"{one.about} (page {one.page})"
            for one in (document.reading.findings if document.reading else ())
            if (grade := type_.grade(one.grade)) and grade.is_most_serious
        ]
        if found:
            remarks = "1 remark" if len(found) == 1 else f"{len(found)} remarks"
            named = ", ".join(dict.fromkeys(found))
            reasons.append(f"The {type_.label.lower()} has {remarks} of the most serious grade: {named}.")
    return [RedFlag("remarks", "Serious remarks", " ".join(reasons))] if reasons else []


def _about_buildings(home: Home) -> list[RedFlag]:
    buildings = home.surroundings.buildings
    if not (buildings and buildings.found and buildings.found.main.can_have_asbestos_roof):
        return []
    reason = (
        "The building register gives the roof a material that can contain asbestos. "
        "Such a roof is costly to replace."
    )
    return [RedFlag("asbestos", "Asbestos in the roof?", reason)]


def _about_water(home: Home) -> list[RedFlag]:
    water = home.surroundings.water
    if water is None or water.found is None:
        return []
    flags = []
    if WaterThreat.FLOOD in water.found.threats:
        flags.append(
            RedFlag(
                "flood", "Flood risk", "The municipality has marked this place, because it can be flooded."
            )
        )
    if WaterThreat.EROSION in water.found.threats:
        flags.append(
            RedFlag(
                "erosion",
                "Erosion risk",
                "The municipality has marked this place, because the sea can take land.",
            )
        )
    hollow = water.found.hollow
    if hollow and _counts(hollow):
        flags.append(
            RedFlag(
                "hollow",
                "Rain can collect",
                f"The home is in or beside a hollow of up to {hollow.depth * 100:.0f} cm deep. "
                f"{hollow.rain:.0f} mm of rain fills it.",
            )
        )
    return flags


def _about_soil(home: Home) -> list[RedFlag]:
    soil = home.surroundings.soil
    on_plot = [one for one in soil.found.cases if one.on_plot] if soil and soil.found else []
    if any(SoilStatus.DOCUMENTED in one.statuses for one in on_plot):
        reason = "The region has documented contamination on this land (V2)."
        return [RedFlag("soil", "Contaminated soil", reason)]
    if on_plot:
        reason = "The region has a reason to suspect contamination on this land (V1)."
        return [RedFlag("soil", "Contaminated soil?", reason)]
    return []


def _about_noise(home: Home) -> list[RedFlag]:
    noise = home.surroundings.noise
    if noise is None or noise.found is None:
        return []
    sources = [
        ("roads", noise.found.road, LOUD_ROAD, 58),
        ("railways", noise.found.rail, LOUD_RAILWAY, 64),
        ("an airport", noise.found.airport, LOUD_AIRPORT, 55),
    ]
    loud = [
        f"The noise from {name} is at least {level.day} dB over a day. The limit for homes is {limit} dB."
        for name, level, least, limit in sources
        if level.day is not None and level.day >= least
    ]
    return [RedFlag("noise", "Heavy noise", " ".join(loud))] if loud else []


def _counts(hollow: Hollow) -> bool:
    return hollow.rain <= MOST_RAIN and hollow.depth >= LEAST_DEPTH
