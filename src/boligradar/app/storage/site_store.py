"""Asks the registers about the place of each home, and stores the answers."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from typing import Any, Literal, NamedTuple

from boligradar.app.storage.database import Database
from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.model import Frozen, Home, HomeType, Sentence, Site, Status, unkeyed
from boligradar.registers.base import Found, PublicRegister, Unavailable

# A service that fails this many times in a row is probably down. One home that it cannot answer about must
# not keep the others waiting.
_FAULTS_IN_A_ROW = 3


class SiteCheck(NamedTuple):
    # The part of `Surroundings` that the answer fills.
    kind: Literal[
        "property",
        "buildings",
        "plans",
        "heritage",
        "water",
        "soil",
        "noise",
        "valuation",
        "price_index",
        "school_district",
        "nature",
        "open_water",
    ]
    register: PublicRegister[Site, Any]
    good_for: timedelta
    # The types of homes that the register can say something about on their own.
    home_types: frozenset[HomeType] = frozenset(HomeType)


class Checking(NamedTuple):
    """How far the questions are, over all registers."""

    done: int
    all: int


def look_up_sites(
    checks: Sequence[SiteCheck],
    database: Database,
    clock: Callable[[], datetime],
    report: Callable[[Checking], None] = lambda _: None,
    must_stop: Callable[[], bool] = lambda: False,
) -> Sentence | None:
    """Ask about the homes for sale that a search wants, and whose answer is missing or old.

    It stops early when `must_stop` says so. The next call continues. Returns why some homes have to wait.
    """
    homes = [
        home
        for home in SearchStore(database).followed(HomeStore(database).all())
        if home.status is Status.FOR_SALE and home.site
    ]
    waiting = [(check, [home for home in homes if _is_due(home, check, clock())]) for check in checks]
    done, all_ = 0, sum(len(due) for _, due in waiting)
    problem: Sentence | None = None
    for check, due in waiting:
        faults = 0
        for number, home in enumerate(due):
            if must_stop():
                return problem
            report(Checking(done + number, all_))
            assert home.site is not None
            [answer] = check.register.lookup([home.site])
            if isinstance(answer, Unavailable):
                problem = problem or unkeyed(answer.reason)
                faults += 1
                if faults == _FAULTS_IN_A_ROW:
                    break
                continue
            faults = 0
            _save(
                database,
                home.id,
                check,
                home.site,
                answer.value if isinstance(answer, Found) else None,
                clock(),
            )
        done += len(due)
    return problem


def _is_due(home: Home, check: SiteCheck, at: datetime) -> bool:
    if home.home_type not in check.home_types:
        return False
    known = getattr(home.surroundings, check.kind)
    return known is None or known.looked_up < at - check.good_for


def _save(
    database: Database, home_id: int, check: SiteCheck, site: Site, found: Frozen | None, at: datetime
) -> None:
    longitude, latitude = site.point
    with database.connect() as db:
        db.execute(
            "REPLACE INTO site_answers VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                home_id,
                check.kind,
                site.street,
                site.postcode,
                latitude,
                longitude,
                at.isoformat(),
                found and found.model_dump_json(),
            ),
        )
