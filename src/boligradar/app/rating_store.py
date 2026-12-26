"""Stores what each person in the household thinks of a home, for each search."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection
from decimal import Decimal

from boligradar.app.database import Database


class RatingStore:
    def __init__(self, database: Database, people: Collection[str]) -> None:
        """Only ratings by `people` count, so a name that left the settings has no say."""
        self._database = database
        self._people = people

    def averages(self, search_id: int) -> dict[int, Decimal]:
        """The average rating of each rated home."""
        with self._database.connect() as db:
            rows = db.execute(
                "SELECT home_id, person, rating FROM ratings WHERE search_id = ?", (search_id,)
            ).fetchall()
        ratings: dict[int, list[int]] = defaultdict(list)
        for row in rows:
            if row["person"] in self._people:
                ratings[row["home_id"]].append(row["rating"])
        return {home_id: Decimal(sum(given)) / len(given) for home_id, given in ratings.items()}

    def of_home(self, search_id: int, home_id: int) -> dict[str, int | None]:
        """The rating by each person. None means that this person has not rated the home."""
        with self._database.connect() as db:
            rows = db.execute(
                "SELECT person, rating FROM ratings WHERE search_id = ? AND home_id = ?", (search_id, home_id)
            ).fetchall()
        given = {row["person"]: row["rating"] for row in rows}
        return {person: given.get(person) for person in self._people}

    def rate(self, search_id: int, home_id: int, person: str, rating: int | None) -> None:
        with self._database.connect() as db:
            if rating is None:
                db.execute(
                    "DELETE FROM ratings WHERE search_id = ? AND home_id = ? AND person = ?",
                    (search_id, home_id, person),
                )
            else:
                db.execute(
                    "INSERT OR REPLACE INTO ratings (search_id, home_id, person, rating) VALUES (?, ?, ?, ?)",
                    (search_id, home_id, person, rating),
                )
