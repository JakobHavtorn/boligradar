"""Stores the user's searches."""

from __future__ import annotations

from collections.abc import Iterable

from boligradar.app.storage.database import Database
from boligradar.model import Area, Home, HomeType
from boligradar.search.search import Search


class SearchStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def all(self) -> dict[int, Search]:
        with self._database.connect() as db:
            rows = db.execute("SELECT id, body FROM searches ORDER BY id").fetchall()
        return {row["id"]: Search.model_validate_json(row["body"]) for row in rows}

    def wanted(self) -> dict[Area, frozenset[HomeType]]:
        """What all searches together need: each area once, in a fixed order, with the types that any search
        there asks for."""
        found: dict[Area, frozenset[HomeType]] = {}
        for search in self.all().values():
            for area in search.areas:
                found[area] = found.get(area, frozenset()) | search.home_types
        return dict(sorted(found.items(), key=lambda one: str(one[0])))

    def followed(self, homes: Iterable[Home]) -> list[Home]:
        """The homes that a collection still checks, because a search asks for their type in their area.

        Any other stored home keeps its last status and price, which can be old.
        """
        wanted = self.wanted()
        return [home for home in homes if any(home.home_type in wanted.get(area, ()) for area in home.areas)]

    def bordered_areas(self) -> list[Area]:
        """The areas whose own borders show on the map. A drawn region shows its drawing instead."""
        regions = [region for search in self.all().values() for region in search.regions]
        return sorted({area for one in regions if one.drawing is None for area in one.areas}, key=str)

    def get(self, search_id: int) -> Search | None:
        with self._database.connect() as db:
            row = db.execute("SELECT body FROM searches WHERE id = ?", (search_id,)).fetchone()
        return Search.model_validate_json(row["body"]) if row else None

    def add(self, search: Search) -> int:
        with self._database.connect() as db:
            search_id = db.execute(
                "INSERT INTO searches (body) VALUES (?)", (search.model_dump_json(),)
            ).lastrowid
        assert search_id is not None
        return search_id

    def replace(self, search_id: int, search: Search) -> bool:
        """Returns False when there is no such search."""
        with self._database.connect() as db:
            changed = db.execute(
                "UPDATE searches SET body = ? WHERE id = ?", (search.model_dump_json(), search_id)
            ).rowcount
        return changed == 1

    def delete(self, search_id: int) -> None:
        with self._database.connect() as db:
            db.execute("DELETE FROM searches WHERE id = ?", (search_id,))
