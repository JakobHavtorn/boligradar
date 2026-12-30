"""Keeps what we have calculated with one network, because each route takes time."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import closing, contextmanager
from datetime import time
from pathlib import Path

from boligradar.model import PlaceKind, Point
from boligradar.travel.nearest import Nearest
from boligradar.travel.places import NearPlace
from boligradar.travel.router import Leg, Mode
from boligradar.travel.trips import Question


class Answers:
    """The file lies beside its network, and goes away with it. So an answer never outlives its roads."""

    def __init__(self, file: Path | None) -> None:
        """Without a file, the answers go away with the program."""
        self._file = file
        self._nearest: dict[Point, Nearest] = {}
        self._legs: dict[Question, Leg | None] = {}
        with self._connect() as db:
            if db is None:
                return
            db.execute(
                "CREATE TABLE IF NOT EXISTS nearest "
                "(longitude REAL, latitude REAL, answer TEXT, PRIMARY KEY (longitude, latitude))"
            )
            for east, north, answer in db.execute("SELECT longitude, latitude, answer FROM nearest"):
                self._nearest[east, north] = _read(answer)
            columns = [row[1] for row in db.execute("PRAGMA table_info(legs)")]
            if columns and "arrive_by" not in columns:
                db.execute("DROP TABLE legs")  # from before public transport: we calculate it again
            db.execute(
                "CREATE TABLE IF NOT EXISTS legs (start_longitude REAL, start_latitude REAL, "
                "end_longitude REAL, end_latitude REAL, mode TEXT, bike_speed REAL, "
                "arrive_by TEXT NOT NULL, "  # '' when the leg is not by public transport
                "minutes REAL, km REAL, ferry INTEGER, leaves TEXT, walk_only INTEGER, "
                "PRIMARY KEY "  # Without a route, minutes is NULL.
                "(start_longitude, start_latitude, end_longitude, end_latitude, mode, bike_speed, arrive_by))"
            )
            for row in db.execute("SELECT * FROM legs"):
                east, north, end_east, end_north, mode, speed, arrive_by, minutes, km, ferry, leaves, walk = (
                    row
                )
                question = Question((east, north), (end_east, end_north), Mode(mode), speed, _time(arrive_by))
                self._legs[question] = (
                    None
                    if minutes is None
                    else Leg(minutes, km, bool(ferry), _time(leaves or ""), bool(walk))
                )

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

    @property
    def legs(self) -> Mapping[Question, Leg | None]:
        """The legs that we have calculated. None for a leg without a route."""
        return self._legs

    def add_legs(self, found: Mapping[Question, Leg | None]) -> None:
        rows = [
            (
                *start,
                *end,
                mode,
                speed,
                arrive_by.isoformat() if arrive_by else "",
                *(
                    (leg.minutes, leg.km, leg.ferry, leg.leaves and leg.leaves.isoformat(), leg.walk_only)
                    if leg
                    else (None,) * 5
                ),
            )
            for (start, end, mode, speed, arrive_by), leg in found.items()
        ]
        with self._connect() as db:
            if db:
                db.executemany(f"INSERT OR REPLACE INTO legs VALUES ({', '.join('?' * 12)})", rows)
        self._legs.update(found)


def _time(text: str) -> time | None:
    return time.fromisoformat(text) if text else None


def _read(answer: str) -> Nearest:
    stored = json.loads(answer)
    return {
        PlaceKind(kind): place and NearPlace(name, km, minutes, point and tuple(point), ferry)
        for kind, place in stored.items()
        for name, km, minutes, point, ferry in [place or [None] * 5]
    }
