"""Places that people go to, from OpenStreetMap: shops, schools, stations and nature."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import closing
from pathlib import Path
from typing import NamedTuple

import numpy as np
import osmium
import shapely
from osmium.filter import TagFilter
from osmium.osm import Area, Node, Way
from pyproj import Transformer

from boligradar.model import VISITED, PlaceKind, Point

# The tags of each kind: https://wiki.openstreetmap.org/wiki/Map_features
_TAGS = {
    ("shop", "supermarket"): PlaceKind.SHOP,
    ("amenity", "school"): PlaceKind.SCHOOL,
    ("amenity", "kindergarten"): PlaceKind.DAYCARE,
    ("amenity", "childcare"): PlaceKind.DAYCARE,
    ("railway", "station"): PlaceKind.STATION,
    ("railway", "halt"): PlaceKind.STATION,
    ("railway", "tram_stop"): PlaceKind.STATION,  # light rail, because Denmark has no trams
    ("leisure", "park"): PlaceKind.PARK,
    ("landuse", "forest"): PlaceKind.FOREST,
    ("natural", "wood"): PlaceKind.FOREST,
    ("natural", "coastline"): PlaceKind.COAST,
    ("natural", "water"): PlaceKind.LAKE,
}
_LEAST = {  # m²
    PlaceKind.FOREST: 50_000,  # A smaller one is a few trees beside a field.
    PlaceKind.LAKE: 10_000,  # A smaller one is a pond.
}
# What can stand in the tag `water` of a lake. Rivers and canals have other words. Harbours often have none.
_LAKES = {None, "lake", "reservoir", "pond", "oxbow", "lagoon"}
# Volunteers use the tag for a school also for places that teach something else, or teach adults.
_NOT_FOR_CHILDREN = re.compile(
    r"gymnasi|efterskole|højskole|musikskole|kulturskole|billedskole|danseskole|køreskole|rideskole"
    r"|ungdomsskole|aftenskole|sprogcent|sprogskole|erhvervs|handelsskole|teknisk skole|tekniske skole"
    r"|\b(vuc|hf|htx|hhx|stx|fgu|sosu|uc|ucl|via|tec|nex?t)\b|social- og sundhed|produktionsskole"
    r"|universitet|akademi",
    re.IGNORECASE,
)
_POINTS = (*VISITED, PlaceKind.PARK)  # kinds that the map can show as a point
_TOUCHES = 1  # metres. A water this close to the coast is a part of the sea, such as a harbour.
_SAME_DAYCARE = 100  # metres. Two that lie closer count as one.
_LOOK_EVERY = 20_000  # objects between two looks at whether the user still wants it

# In metres, so that a distance needs no more thought.
_TO_METRES = Transformer.from_crs(4326, 25832, always_xy=True)
_TO_DEGREES = Transformer.from_crs(25832, 4326, always_xy=True)


class Place(NamedTuple):
    kind: PlaceKind
    name: str  # empty when the map has none
    point: Point


class NearPlace(NamedTuple):
    """The place of a kind that is nearest to a home."""

    name: str
    km: float
    minutes: float | None  # on foot. None for a straight line.
    point: Point | None  # For a straight line, the nearest spot of the edge. None inside the area.
    ferry: bool = False  # Whether the only way that we found has a ferry. The minutes leave out the wait.


class Entry(NamedTuple):
    """A place with its outline: a point, an area or a line, in longitude and latitude."""

    kind: PlaceKind
    name: str
    outline: shapely.Geometry


def read_places(roads: Path, still_wanted: Callable[[], None] = lambda: None) -> list[Entry]:
    """The places in a file of OpenStreetMap. When `still_wanted` raises, the work stops."""
    tags = TagFilter(*_TAGS)
    shapes = osmium.geom.WKBFactory()
    kinds, names, found = [], [], []
    objects = osmium.FileProcessor(str(roads)).with_areas(tags).with_filter(tags)
    for number, one in enumerate(objects):
        if number % _LOOK_EVERY == 0:
            still_wanted()
        kind = next(kind for tag, kind in _TAGS.items() if one.tags.get(tag[0]) == tag[1])
        name = one.tags.get("name") or ""
        if kind is PlaceKind.SCHOOL and _NOT_FOR_CHILDREN.search(name):
            continue
        if kind is PlaceKind.LAKE and (one.tags.get("water") not in _LAKES or "harbour" in one.tags):
            continue
        try:
            if isinstance(one, Way) and kind is PlaceKind.COAST:
                shape = shapes.create_linestring(one)
            elif isinstance(one, Area) and kind is not PlaceKind.COAST:
                shape = shapes.create_multipolygon(one)
            elif isinstance(one, Node) and kind in _POINTS:
                shape = shapes.create_point(one)
            else:
                continue
        except RuntimeError:  # A volunteer has not finished it.
            continue
        kinds.append(kind)
        names.append(name)
        found.append(shape)
    outlines = shapely.from_wkb(found)
    metres = _in_metres(outlines)
    sizes = shapely.area(metres)
    coast = shapely.STRtree(metres[[kind is PlaceKind.COAST for kind in kinds]])
    at_sea = set(coast.query(metres, "dwithin", _TOUCHES)[0].tolist())
    return [
        Entry(kind, name, outline)
        for number, (kind, name, outline, size) in enumerate(zip(kinds, names, outlines, sizes, strict=True))
        if size >= _LEAST.get(kind, 0) and not (kind is PlaceKind.LAKE and number in at_sea)
    ]


def add_daycares(entries: Iterable[Entry], buildings: Sequence[Point]) -> list[Entry]:
    """The places, and a daycare without a name for each building that has none near it.

    A daycare can have more than one building.
    """
    entries = list(entries)
    known = [entry.outline for entry in entries if entry.kind is PlaceKind.DAYCARE]
    shapes = np.array([*known, *shapely.points(np.array(buildings).reshape(-1, 2))], object)
    metres = _in_metres(shapes)
    tree = shapely.STRtree(metres)
    taken = np.arange(len(shapes)) < len(known)
    for at in range(len(known), len(shapes)):
        if not taken[tree.query(metres[at], "dwithin", _SAME_DAYCARE)].any():
            taken[at] = True
            entries.append(Entry(PlaceKind.DAYCARE, "", shapes[at]))
    return entries


def save_places(file: Path, entries: Iterable[Entry]) -> None:
    with closing(sqlite3.connect(file)) as db, db:
        db.execute("CREATE TABLE places (kind TEXT, name TEXT, outline BLOB)")
        rows = ((kind, name, shapely.to_wkb(outline)) for kind, name, outline in entries)
        db.executemany("INSERT INTO places VALUES (?, ?, ?)", rows)


def load_places(file: Path) -> Places:
    with closing(sqlite3.connect(file)) as db:
        rows = db.execute("SELECT kind, name, outline FROM places").fetchall()
    outlines = shapely.from_wkb([row[2] for row in rows])
    return Places(
        Entry(PlaceKind(kind), name, one) for (kind, name, _), one in zip(rows, outlines, strict=True)
    )


def _in_metres(shapes: np.ndarray) -> np.ndarray:
    moved: np.ndarray = shapely.transform(shapes, _TO_METRES.transform, interleaved=False)
    return moved


class _Points(NamedTuple):
    """The places of a kind that people walk to."""

    places: list[Place]
    metres: np.ndarray


class _Areas(NamedTuple):
    names: list[str]
    tree: shapely.STRtree


_NAMED_WITHIN = 15.0  # km. A school of a district lies in the municipality of the home.
# Words that say nothing about which school it is. A district can be named "Vestre Skole_Udskoling".
_COMMON_WORDS = frozenset({"skole", "skolen", "skoles", "afd", "afdeling", "udskoling", "indskoling", "og"})
# Parts of words that mark a school without a district. Such a school can have the name of the town, so that
# "Helsingør Privatskole" has all words of the district "Helsingør".
_WITHOUT_DISTRICT = (
    "privat",
    "friskole",
    "realskole",
    "efterskole",
    "lilleskole",
    "steiner",
    "montessori",
    "international",
    "kristne",
    "katolsk",
    "gymnasium",
    "specialskole",
)


def _words(name: str) -> frozenset[str]:
    cleaned = "".join(letter if letter.isalnum() else " " for letter in name.casefold())
    return frozenset(cleaned.split()) - _COMMON_WORDS


def _has_no_district(words: frozenset[str]) -> bool:
    return any(part in word for word in words for part in _WITHOUT_DISTRICT)


class Places:
    """The places of one network, ready to search."""

    def __init__(self, entries: Iterable[Entry]) -> None:
        self._points: dict[PlaceKind, _Points] = {}
        self._areas: dict[PlaceKind, _Areas] = {}
        by_kind: dict[PlaceKind, list[Entry]] = {kind: [] for kind in PlaceKind}
        for entry in entries:
            by_kind[entry.kind].append(entry)
        for kind, found in by_kind.items():
            outlines = np.array([entry.outline for entry in found], object)
            if kind in VISITED:
                middles = shapely.get_coordinates(shapely.centroid(outlines)).round(6)
                places = [
                    Place(kind, entry.name, (east, north))
                    for entry, (east, north) in zip(found, middles.tolist(), strict=True)
                ]
                metres = np.column_stack(_TO_METRES.transform(middles[:, 0], middles[:, 1]))
                self._points[kind] = _Points(places, metres)
            else:
                tree = shapely.STRtree(_in_metres(outlines))
                self._areas[kind] = _Areas([entry.name for entry in found], tree)

    def by_distance(self, kind: PlaceKind, start: Point) -> Iterator[tuple[float, Place]]:
        """The places that people walk to, the nearest first, with their distance in a straight line in km."""
        places, metres = self._points[kind]
        distances = np.hypot(*(metres - _TO_METRES.transform(*start)).T) / 1000
        return ((float(distances[one]), places[one]) for one in np.argsort(distances, kind="stable"))

    def named(
        self, kind: PlaceKind, start: Point, name: str, within_km: float = _NAMED_WITHIN
    ) -> Place | None:
        """The place of a kind that this name means, such as the school of a district. None when in doubt.

        It is the nearest one with the same words, apart from common words such as "skole". Without such a
        place, it is the only one where the words of one name hold those of the other.
        """
        wanted = _words(name)
        if not wanted:
            return None
        partly: dict[frozenset[str], Place] = {}
        for km, place in self.by_distance(kind, start):
            if km > within_km:
                break
            found = _words(place.name)
            if found == wanted:
                return place
            if found and (wanted < found or found < wanted) and not _has_no_district(found - wanted):
                partly.setdefault(found, place)
        return next(iter(partly.values())) if len(partly) == 1 else None

    def on_the_way(
        self, kind: PlaceKind, trips: Sequence[tuple[Point, Point | None, float]], most: int
    ) -> list[Place]:
        """The places with the shortest detour in a straight line, over some trips.

        A trip has the stops before and after the place, and how often people go there. Without the second
        stop, the place is an end of the trip.
        """
        places, metres = self._points[kind]
        total = np.zeros(len(places))
        for start, end, often in trips:
            for stop in (start, end):
                if stop:
                    total += often * np.hypot(*(metres - _TO_METRES.transform(*stop)).T)
        return [places[one] for one in np.argsort(total, kind="stable")[:most]]

    def edge(self, kind: PlaceKind, start: Point) -> NearPlace | None:
        """The nearest park, forest, coast or lake, in a straight line to its edge. It is 0 inside."""
        names, tree = self._areas[kind]
        here = shapely.Point(_TO_METRES.transform(*start))
        found, distances = tree.query_nearest(here, return_distance=True)
        if not len(found):
            return None
        # A park can lie in a forest. Then both hold the home, and one with a name says more.
        best = max(found, key=lambda one: bool(names[one]))
        spot = None
        if distances[0] > 0:
            line = shapely.shortest_line(tree.geometries[best], here)
            east, north = _TO_DEGREES.transform(*line.coords[0])
            spot = (round(east, 6), round(north, 6))
        return NearPlace(names[best], float(distances[0]) / 1000, None, spot)
