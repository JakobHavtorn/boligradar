"""Looks up the borders of the areas in the searches, and stores them for the map."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta

from boligradar.app.storage.database import Database
from boligradar.app.storage.search_store import SearchStore
from boligradar.model import Area, Border, Sentence, unkeyed
from boligradar.registers.base import Found, PublicRegister, Unavailable

type Borders = PublicRegister[Area, Border]

# A new postcode can be missing from the register for a while.
_ASK_AGAIN_AFTER = timedelta(days=30)


class BorderStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def all(self) -> Mapping[Area, Border]:
        """The borders that we know. An area that was not looked up or not found is missing."""
        with self._database.connect() as db:
            rows = db.execute("SELECT kind, code, polygons FROM area_borders WHERE polygons IS NOT NULL")
            return {Area(kind=row["kind"], code=row["code"]): json.loads(row["polygons"]) for row in rows}

    def answered_since(self, limit: datetime) -> set[Area]:
        """The areas with a border, and those that were not found after `limit`."""
        with self._database.connect() as db:
            rows = db.execute(
                "SELECT kind, code FROM area_borders WHERE polygons IS NOT NULL OR looked_up >= ?",
                (limit.isoformat(),),
            )
            return {Area(kind=row["kind"], code=row["code"]) for row in rows}

    def save(self, area: Area, border: Border | None, at: datetime) -> None:
        polygons = None if border is None else json.dumps(border, separators=(",", ":"))
        with self._database.connect() as db:
            db.execute(
                "REPLACE INTO area_borders VALUES (?, ?, ?, ?)",
                (area.kind, area.code, at.isoformat(), polygons),
            )


def look_up_borders(register: Borders, database: Database, clock: Callable[[], datetime]) -> Sentence | None:
    """Look up the areas of all searches that need it. Returns why some have to wait for the next time."""
    at, store = clock(), BorderStore(database)
    known = store.answered_since(at - _ASK_AGAIN_AFTER)
    waiting = [area for area in SearchStore(database).bordered_areas() if area not in known]
    problem: Sentence | None = None
    for area, answer in zip(waiting, register.lookup(waiting), strict=True):
        if isinstance(answer, Unavailable):
            problem = problem or unkeyed(answer.reason)
            continue
        store.save(area, answer.value if isinstance(answer, Found) else None, at)
    return problem
