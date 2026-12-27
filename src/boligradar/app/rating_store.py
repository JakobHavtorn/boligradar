"""Stores what each person in the household thinks of a home, for each search."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection
from decimal import Decimal

from boligradar.app.database import Database
from boligradar.app.home_store import MEMBERS, first_id

# A person can have rated two homes that turn out to be one. Then the rating of the first home counts, so the
# queries read it last.
_SELECT = """SELECT coalesce(same_as, homes.id) AS first_id, person, rating
    FROM ratings JOIN homes ON homes.id = home_id"""


class RatingStore:
    def __init__(self, database: Database, people: Collection[str]) -> None:
        """Only ratings by `people` count, so a name that left the settings has no say."""
        self._database = database
        self._people = people

    def averages(self, search_id: int) -> dict[int, Decimal]:
        """The average rating of each rated home."""
        with self._database.connect() as db:
            rows = db.execute(
                f"{_SELECT} WHERE search_id = ? ORDER BY homes.id DESC", (search_id,)
            ).fetchall()
        given = {(row["first_id"], row["person"]): row["rating"] for row in rows}
        ratings: dict[int, list[int]] = defaultdict(list)
        for (home_id, person), rating in given.items():
            if person in self._people:
                ratings[home_id].append(rating)
        return {home_id: Decimal(sum(given)) / len(given) for home_id, given in ratings.items()}

    def of_home(self, search_id: int, home_id: int) -> dict[str, int | None]:
        """The rating by each person. None means that this person has not rated the home."""
        with self._database.connect() as db:
            rows = db.execute(
                f"{_SELECT} WHERE search_id = ? AND homes.id IN {MEMBERS} ORDER BY homes.id DESC",
                (search_id, home_id),
            ).fetchall()
        given = {row["person"]: row["rating"] for row in rows}
        return {person: given.get(person) for person in self._people}

    def rate(self, search_id: int, home_id: int, person: str, rating: int | None) -> None:
        """None takes the rating back, also from the homes that are combined with this one."""
        with self._database.connect() as db:
            home_id = first_id(db, home_id)
            if rating is None:
                db.execute(
                    f"DELETE FROM ratings WHERE search_id = ? AND person = ? AND home_id IN {MEMBERS}",
                    (search_id, person, home_id),
                )
            else:
                db.execute(
                    "INSERT OR REPLACE INTO ratings (search_id, home_id, person, rating) VALUES (?, ?, ?, ?)",
                    (search_id, home_id, person, rating),
                )
