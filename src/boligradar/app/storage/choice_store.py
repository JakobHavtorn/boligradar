"""Stores the places that the user chose for a home, such as another daycare than the closest."""

from __future__ import annotations

from collections import defaultdict

from boligradar.app.storage.database import Database
from boligradar.app.storage.home_store import MEMBERS, first_id
from boligradar.model import PlaceKind
from boligradar.travel.places import Place
from boligradar.travel.trips import Choice

# When two homes turn out to be one, the choice of the first counts, so
# the query reads it last.
_SELECT = """SELECT coalesce(same_as, homes.id) AS first_id, place, kind, name, longitude, latitude
    FROM place_choices JOIN homes ON homes.id = home_id
    WHERE search_id = ? ORDER BY homes.id DESC"""


class ChoiceStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def all(self, search_id: int) -> dict[int, Choice]:
        """The choices for each home of a search that has any."""
        with self._database.connect() as db:
            rows = db.execute(_SELECT, (search_id,)).fetchall()
        choices: dict[int, Choice] = defaultdict(dict)
        for row in rows:
            point = row["longitude"], row["latitude"]
            choices[row["first_id"]][row["place"]] = Place(PlaceKind(row["kind"]), row["name"], point)
        return dict(choices)

    def choose(self, search_id: int, home_id: int, place: str, chosen: Place | None) -> None:
        """None takes the choice back, also from the homes that are combined with this one."""
        with self._database.connect() as db:
            home_id = first_id(db, home_id)
            db.execute(
                f"DELETE FROM place_choices WHERE search_id = ? AND place = ? AND home_id IN {MEMBERS}",
                (search_id, place, home_id),
            )
            if chosen:
                db.execute(
                    "INSERT INTO place_choices VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (search_id, home_id, place, chosen.kind, chosen.name, *chosen.point),
                )
