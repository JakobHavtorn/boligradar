"""Adds what the other modules calculate about a home, so that a search can use it."""

from __future__ import annotations

from datetime import date

from boligradar.app.settings import Settings
from boligradar.costs.maintenance import estimate_maintenance
from boligradar.model import Home
from boligradar.search.fields import Subject, Value


def assess(home: Home, settings: Settings, today: date) -> Subject:
    calculated: dict[str, Value | None] = {
        "maintenance": estimate_maintenance(home, settings.maintenance, today.year).monthly,
    }
    return Subject(home, today, calculated)
