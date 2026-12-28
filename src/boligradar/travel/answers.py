"""Keeps what we have calculated with one network, because each route takes time."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import closing, contextmanager
from pathlib import Path

from boligradar.model import PlaceKind, Point
from boligradar.travel.nearest import Nearest
from boligradar.travel.places import NearPlace


class Answers:
    """The file lies beside its network, and goes away with it. So an answer never outlives its roads."""

    def __init__(self, file: Path | None) -> None:
        """Without a file, the answers go away with the program."""
        self._file = file
        self._nearest: dict[Point, Nearest] = {}
        with self._connect() as db:
            if db is None:
                return
            db.execute(
                "CREATE TABLE IF NOT EXISTS nearest "
                "(longitude REAL, latitude REAL, answer TEXT, PRIMARY KEY (longitude, latitude))"
            )
            for east, north, answer in db.execute("SELECT longitude, latitude, answer FROM nearest"):
                self._nearest[east, north] = _read(answer)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection | None]:
        if self._file is None:
            yield None
            return
        with closing(sqlite3.connect(self._file, timeout=30)) as db, db:
            yield db

    def nearest(self, start: Point) -> Nearest | None:
        """None when we have not calculated it."""
        return self._nearest.get(start)

    def add_nearest(self, found: Mapping[Point, Nearest]) -> None:
        rows = [(*start, json.dumps(answer)) for start, answer in found.items()]
        with self._connect() as db:
            if db:
                db.executemany("INSERT OR REPLACE INTO nearest VALUES (?, ?, ?)", rows)
        self._nearest.update(found)


def _read(answer: str) -> Nearest:
    stored = json.loads(answer)
    return {
        PlaceKind(kind): place and NearPlace(name, km, minutes, point and tuple(point), ferry)
        for kind, place in stored.items()
        for name, km, minutes, point, ferry in [place or [None] * 5]
    }
