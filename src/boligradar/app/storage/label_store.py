"""Stores what a person says about a text or some photos, and what a model says about the same."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import NamedTuple

from pydantic import TypeAdapter

from boligradar.app.storage.database import Database
from boligradar.app.storage.reading_store import Versions
from boligradar.model import FactValue, Frozen, Photo

_FACTS = TypeAdapter(dict[str, FactValue | None])
_PHOTOS = TypeAdapter(tuple[Photo, ...])


class Medium(StrEnum):
    TEXT = "text"
    PHOTOS = "photos"


class Material(NamedTuple):
    """What a person and a model judge: one text, or some photos."""

    listing_id: int
    medium: Medium
    content: str  # the text, or the photos as JSON

    @classmethod
    def of_photos(cls, listing_id: int, photos: tuple[Photo, ...]) -> Material:
        return cls(listing_id, Medium.PHOTOS, _PHOTOS.dump_json(photos).decode())

    @property
    def photos(self) -> tuple[Photo, ...]:
        return _PHOTOS.validate_json(self.content)


class Label(NamedTuple):
    home_id: int
    material: Material
    facts: Mapping[str, FactValue | None]  # None means "not stated"


class Trial(Frozen):
    """What a model says about some material."""

    facts: dict[str, FactValue]
    asked: tuple[str, ...]
    is_answered: bool = True  # False when nobody could use the answer. Then it states no fact.
    after_retry: tuple[str, ...] = ()  # the facts whose first quote we rejected
    claims: int = 0  # how many claims with a quote the model made, also in later tries
    rejected: int = 0  # how many of those we rejected
    seconds: float
    cost: Decimal | None  # at list price, in dollars


class LabelStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def label(self, material: Material, facts: Mapping[str, FactValue | None], at: datetime) -> None:
        """Replaces the label of an older text or other photos of the same listing."""
        with self._database.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO labels VALUES (?, ?, ?, ?, ?)",
                (material.listing_id, material.medium, at.isoformat(), material.content, json.dumps(facts)),
            )

    def all(self) -> list[Label]:
        with self._database.connect() as db:
            rows = db.execute(
                """SELECT labels.*, coalesce(same_as, homes.id) AS home_id FROM labels
                JOIN listings ON listings.id = listing_id JOIN homes ON homes.id = listings.home_id
                ORDER BY labels.at, listing_id, medium DESC"""
            ).fetchall()
        return [
            Label(
                row["home_id"],
                Material(row["listing_id"], Medium(row["medium"]), row["material"]),
                _FACTS.validate_json(row["facts"]),
            )
            for row in rows
        ]

    def of(self, material: Material) -> Mapping[str, FactValue | None] | None:
        """What the person said about exactly this."""
        return next((one.facts for one in self.all() if one.material == material), None)

    def add_trial(
        self, material: Material, model: str, versions: Versions, trial: Trial, at: datetime
    ) -> None:
        with self._database.connect() as db:
            db.execute(
                """INSERT INTO trials
                    (listing_id, medium, at, material, model, prompt_version, schema_version, result)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    material.listing_id,
                    material.medium,
                    at.isoformat(),
                    material.content,
                    model,
                    *versions,
                    trial.model_dump_json(),
                ),
            )

    def trials(self, model: str, versions: Mapping[Medium, Versions]) -> dict[Material, Trial]:
        """The last trial of this model with each material, with the questions as they are now."""
        with self._database.connect() as db:
            rows = db.execute("SELECT * FROM trials WHERE model = ? ORDER BY id", (model,)).fetchall()
        return {
            Material(row["listing_id"], medium, row["material"]): Trial.model_validate_json(row["result"])
            for row in rows
            if versions[medium := Medium(row["medium"])] == (row["prompt_version"], row["schema_version"])
        }
