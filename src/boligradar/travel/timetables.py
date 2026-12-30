"""Reads the timetables of public transport: one GTFS file, which `rejseplanen` gets."""

from __future__ import annotations

import csv
import io
import zipfile
from collections import Counter
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import NamedTuple

_WEEKDAYS = (1, 2, 3)  # Tuesday to Thursday: no day at the end of a week, when some lines run less
_NEEDED = ("stops.txt", "routes.txt", "trips.txt", "stop_times.txt")


class TimetableError(Exception):
    """The timetables could not be got or read. The message is for the user."""


class TimetableInfo(NamedTuple):
    first: date  # the first day that the timetables cover
    last: date
    weekday: date  # the normal weekday that the travel times use
    changed: str  # `Last-Modified` of the file, to ask for a newer one
    downloaded: date


def read_timetable(file: Path, changed: str, today: date) -> TimetableInfo:
    """The days of the file, and the weekday with the most departures from tomorrow on. We got it `today`."""
    try:
        with zipfile.ZipFile(file) as archive:
            names = set(archive.namelist())
            if missing := [name for name in _NEEDED if name not in names]:
                raise TimetableError(f"The file of the timetables lacks {', '.join(missing)}.")
            services = Counter(row["service_id"] for row in _rows(archive, "trips.txt"))
            per_day = _trips_per_day(archive, names, services)
    except (zipfile.BadZipFile, KeyError, ValueError, UnicodeDecodeError) as error:
        raise TimetableError("The file of the timetables has a form that we cannot read.") from error
    if not per_day:
        raise TimetableError("The file of the timetables has no day with a departure.")
    normal = [day for day in per_day if day > today and day.weekday() in _WEEKDAYS]
    if not normal:
        raise TimetableError("The timetables end before the next normal weekday. Download newer ones.")
    weekday = max(normal, key=lambda day: (per_day[day], -day.toordinal()))
    return TimetableInfo(min(per_day), max(per_day), weekday, changed, today)


def _rows(archive: zipfile.ZipFile, name: str) -> Iterator[dict[str, str]]:
    with archive.open(name) as opened:
        yield from csv.DictReader(io.TextIOWrapper(opened, encoding="utf-8-sig"))


def _trips_per_day(archive: zipfile.ZipFile, names: set[str], services: Counter[str]) -> Counter[date]:
    """How many trips run on each day, after the changes for single days."""
    running: dict[date, set[str]] = {}
    if "calendar.txt" in names:
        weekdays = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
        for row in _rows(archive, "calendar.txt"):
            day, end = _day(row["start_date"]), _day(row["end_date"])
            while day <= end:
                if row[weekdays[day.weekday()]] == "1":
                    running.setdefault(day, set()).add(row["service_id"])
                day += timedelta(days=1)
    if "calendar_dates.txt" in names:
        for row in _rows(archive, "calendar_dates.txt"):
            day, service = _day(row["date"]), row["service_id"]
            if row["exception_type"] == "1":
                running.setdefault(day, set()).add(service)
            else:
                running.get(day, set()).discard(service)
    found = Counter({day: sum(services[one] for one in ids) for day, ids in running.items()})
    return +found  # without the days that have no trip


def _day(text: str) -> date:
    return datetime.strptime(text, "%Y%m%d").date()
