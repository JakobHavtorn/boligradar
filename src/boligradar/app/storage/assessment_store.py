"""Stores what people think of a home, for each search."""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import Field, StringConstraints, model_validator

from boligradar.app.storage.database import Database
from boligradar.app.storage.home_store import MEMBERS, first_id, now
from boligradar.model import Frozen

type Rating = Annotated[int, Field(ge=0, le=2)]  # 0 is no, 1 is maybe and 2 is yes
type Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class Opinion(Frozen):
    """What a person can change in an assessment."""

    rating: Rating | None = None  # 0 is no, 1 is maybe and 2 is yes
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=10_000)] = ""

    @model_validator(mode="after")
    def _says_something(self) -> Self:
        if self.rating is None and not self.text:
            raise ValueError("An assessment needs a rating or a text.")
        return self


class NewAssessment(Opinion):
    person: Name


class Assessment(NewAssessment):
    id: str
    written: datetime | None  # None for a rating from before we kept the time
    changed: datetime | None


# The oldest first. SQLite puts those without a time before all others. When one person has two such ratings,
# that of the home that we knew first comes last, so it counts.
_ORDER = "ORDER BY written, home_id DESC, assessments.rowid"


class AssessmentStore:
    def __init__(self, database: Database, clock: Callable[[], datetime] = now) -> None:
        self._database = database
        self._clock = clock

    def averages(self, search_id: int) -> dict[int, Decimal]:
        """The average rating of each rated home. The newest rating of each person counts."""
        with self._database.connect() as db:
            rows = db.execute(
                f"""SELECT coalesce(same_as, homes.id) AS first_id, person, rating
                FROM assessments JOIN homes ON homes.id = home_id
                WHERE search_id = ? AND rating IS NOT NULL {_ORDER}""",
                (search_id,),
            ).fetchall()
        newest = {(row["first_id"], row["person"]): row["rating"] for row in rows}
        ratings: dict[int, list[int]] = defaultdict(list)
        for (home_id, _), rating in newest.items():
            ratings[home_id].append(rating)
        return {home_id: Decimal(sum(given)) / len(given) for home_id, given in ratings.items()}

    def of_home(self, search_id: int, home_id: int) -> list[Assessment]:
        """The newest first, with those of the homes that are combined with this one."""
        with self._database.connect() as db:
            rows = db.execute(
                f"""SELECT id, person, rating, text, written, changed FROM assessments
                WHERE search_id = ? AND home_id IN {MEMBERS} {_ORDER}""",
                (search_id, home_id),
            ).fetchall()
        return [Assessment.model_validate(dict(row)) for row in reversed(rows)]

    def add(self, search_id: int, home_id: int, new: NewAssessment) -> None:
        with self._database.connect() as db:
            db.execute(
                """INSERT INTO assessments (id, search_id, home_id, person, rating, text, written)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    uuid.uuid4().hex,
                    search_id,
                    first_id(db, home_id),
                    new.person,
                    new.rating,
                    new.text,
                    self._clock().isoformat(),
                ),
            )

    def change(self, assessment_id: str, opinion: Opinion) -> bool:
        """Whether there is such an assessment. Its person and its time stay."""
        with self._database.connect() as db:
            done = db.execute(
                "UPDATE assessments SET rating = ?, text = ?, changed = ? WHERE id = ?",
                (opinion.rating, opinion.text, self._clock().isoformat(), assessment_id),
            )
        return done.rowcount > 0

    def remove(self, assessment_id: str) -> None:
        with self._database.connect() as db:
            db.execute("DELETE FROM assessments WHERE id = ?", (assessment_id,))
