"""Finds the stored homes that are the same home, and the ones that may be.

It only links homes. Listings, assessments, notes and history stay where they are, so each run decides
again, and a match that was wrong can be taken back.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Callable
from datetime import datetime, timedelta
from decimal import Decimal
from enum import Enum
from itertools import combinations
from typing import NamedTuple

from boligradar.app.storage.database import Database
from boligradar.app.storage.event_store import add_change
from boligradar.app.storage.history import Change, ChangeKind
from boligradar.app.storage.home_store import MEMBERS, read_home
from boligradar.model import HomeType, ListingFields, Status
from boligradar.registers.street_address import StreetAddress

# Sources learn of a sale at different times. After this time, a home for sale is a new case.
_RESALE_AFTER = timedelta(days=30)


class Verdict(Enum):
    SAME = 1
    MAYBE = 2
    DIFFERENT = 3


class Stored(NamedTuple):
    """What decides whether a stored home is the same as another one."""

    id: int
    written: str  # the address in plain letters
    address: StreetAddress | None  # None when we cannot take the address apart
    register_id: str | None  # None when the register does not know this home, or has not answered
    cases: frozenset[str]  # the case numbers of its selling agents, as the indexes write them
    offered_by: frozenset[str]  # the indexes that show it for sale
    living_areas: frozenset[Decimal]
    first_seen: datetime
    sold: datetime | None  # when a source said so
    # Whether the address tells this dwelling from all others. For an apartment, a house number is not enough.
    names_dwelling: bool
    is_plot: bool
    plot_sizes: frozenset[Decimal]

    def was_sold_before(self, other: Stored) -> bool:
        return self.sold is not None and self.sold + _RESALE_AFTER < other.first_seen


def compare(one: Stored, other: Stored) -> Verdict:
    """Whether two homes with the same postcode are the same home."""
    if one.was_sold_before(other) or other.was_sold_before(one):
        return Verdict.DIFFERENT
    is_offered = one.offered_by and other.offered_by
    if one.is_plot != other.is_plot:  # A house can also be for sale as the plot under it.
        return Verdict.MAYBE if is_offered and _may_be_same(one, other) else Verdict.DIFFERENT
    if _may_be_same_address(one, other) and one.cases & other.cases and not one.offered_by & other.offered_by:
        return Verdict.SAME  # One index can leave out the floor or the door that the other one gives.
    if one.register_id and other.register_id:
        is_same_address = one.register_id == other.register_id
    else:
        is_same_address = one.written == other.written
    if is_same_address and one.names_dwelling and other.names_dwelling:
        # An index shows a home once. Two entries can be two dwellings with one house number.
        is_unsure = one.offered_by & other.offered_by or _look_like_two_plots(one, other)
        return Verdict.MAYBE if is_unsure else Verdict.SAME
    return Verdict.MAYBE if is_offered and _may_be_same(one, other) else Verdict.DIFFERENT


def _look_like_two_plots(one: Stored, other: Stored) -> bool:
    """Whether what we know of two plots differs. The parts of a divided plot often keep one house number."""
    if not (one.is_plot and other.is_plot):
        return False
    known = (one.cases, other.cases), (one.plot_sizes, other.plot_sizes)
    return any(mine and theirs and mine.isdisjoint(theirs) for mine, theirs in known)


def _may_be_same_address(one: Stored, other: Stored) -> bool:
    if one.address is None or other.address is None:  # A plot often has a street and no number.
        return one.written == other.written
    return one.address.may_be(other.address)


def _may_be_same(one: Stored, other: Stored) -> bool:
    """Whether one address says no more than the other, such as no floor, and the living areas can agree."""
    if not _may_be_same_address(one, other):
        return False
    areas = one.living_areas, other.living_areas
    return not all(areas) or not areas[0].isdisjoint(areas[1])


def combine_homes(database: Database, clock: Callable[[], datetime]) -> None:
    """Link the homes that are the same, and take back the links that no longer hold."""
    with database.connect() as db:
        links: dict[int, int | None] = {}
        maybe: set[tuple[int, int]] = set()
        apart = {(row["home_id"], row["other_id"]) for row in db.execute("SELECT * FROM kept_apart")}
        for homes in _by_postcode(db).values():
            _combine_postcode(homes, apart, links, maybe)
        _store_links(db, links, clock())
        _store_possible_duplicates(db, maybe | {(other, one) for one, other in maybe})


def _combine_postcode(
    homes: list[Stored],
    apart: set[tuple[int, int]],
    links: dict[int, int | None],
    maybe: set[tuple[int, int]],
) -> None:
    """Homes come in the order of their ids, so the first home that we stored stands for all of them."""
    # Only homes on the same street and number can match, so most pairs need no comparison.
    verdicts: defaultdict[tuple[int, int], Verdict] = defaultdict(lambda: Verdict.DIFFERENT)
    for near in _near(homes):
        for one, other in combinations(near, 2):
            if (one.id, other.id) not in apart:
                verdicts[one.id, other.id] = compare(one, other)
    groups: list[list[Stored]] = []
    of_home: dict[int, list[Stored]] = {}
    matches = defaultdict(list)
    for (low, high), verdict in verdicts.items():
        if verdict is Verdict.SAME:
            matches[high].append(low)
    for home in homes:
        near_groups = (of_home[low] for low in sorted(matches[home.id]))
        group = next(
            (
                group
                for group in near_groups
                if all(verdicts[one.id, home.id] is Verdict.SAME for one in group)
            ),
            None,
        )
        if group is None:
            group = []
            groups.append(group)
        group.append(home)
        of_home[home.id] = group
        links[home.id] = group[0].id if len(group) > 1 else None
    for (low, high), verdict in list(verdicts.items()):
        first, second = of_home[low][0].id, of_home[high][0].id
        if verdict is not Verdict.DIFFERENT and first != second:
            maybe.add((first, second))


def _near(homes: list[Stored]) -> list[list[Stored]]:
    """The homes that can be the same: with one register ID, or with one street and number."""
    near = defaultdict(list)
    for home in homes:
        plain = home.address.normalised if home.address else None
        near[(plain.street, plain.number) if plain else (home.written, "")].append(home)
        if home.register_id:
            near[(home.register_id, "register")].append(home)
    return [some for some in near.values() if len(some) > 1]


def _by_postcode(db: sqlite3.Connection) -> dict[str, list[Stored]]:
    rows = db.execute(
        """SELECT homes.id, homes.street, homes.postcode, homes.home_type, lookup.register_id,
            lookup.is_house_number FROM homes
        LEFT JOIN address_lookups AS lookup ON lookup.home_id = homes.id AND lookup.street = homes.street
            AND lookup.postcode = homes.postcode
        ORDER BY homes.id"""
    ).fetchall()
    listings = defaultdict(list)
    for listing in db.execute(
        """SELECT home_id, source, status, fields, first_seen, updated, case_number,
            EXISTS (SELECT 1 FROM listing_areas WHERE listing_id = listings.id) AS in_index
        FROM listings"""
    ):
        listings[listing["home_id"]].append(listing)
    found = defaultdict(list)
    for row in rows:
        if own := listings[row["id"]]:
            found[row["postcode"]].append(_stored(row, own))
    return found


def _stored(row: sqlite3.Row, listings: list[sqlite3.Row]) -> Stored:
    address = StreetAddress.parse(row["street"], row["postcode"])
    fields = [ListingFields.model_validate_json(one["fields"]) for one in listings]
    sold = [datetime.fromisoformat(one["updated"]) for one in listings if one["status"] == Status.SOLD]
    home_type = HomeType(row["home_type"])
    is_in_building = home_type.is_shared
    is_plot = not home_type.has_building
    # All apartments of a house number share its ID.
    register_id = None if is_in_building and row["is_house_number"] else row["register_id"]
    has_both = bool(address and address.floor and address.door)
    return Stored(
        id=row["id"],
        written=str(address.normalised) if address else "".join(row["street"].casefold().split()),
        address=address,
        register_id=register_id,
        cases=frozenset(one["case_number"] for one in listings if one["case_number"]),
        offered_by=frozenset(
            one["source"] for one in listings if one["in_index"] and one["status"] == Status.FOR_SALE
        ),
        living_areas=frozenset(one.living_area for one in fields if one.living_area is not None),
        first_seen=min(datetime.fromisoformat(one["first_seen"]) for one in listings),
        sold=max(sold, default=None),
        # With a floor and no door, the register decides whether the address names one dwelling.
        # Many plots can lie on one road, and only a house number tells them apart.
        names_dwelling=address is not None and "," not in address.street
        if is_plot
        else not is_in_building or register_id is not None or has_both,
        is_plot=is_plot,
        plot_sizes=frozenset(one.plot_size for one in fields if one.plot_size is not None),
    )


def _store_links(db: sqlite3.Connection, links: dict[int, int | None], at: datetime) -> None:
    known = {row["id"]: row["same_as"] for row in db.execute("SELECT id, same_as FROM homes")}
    changed = {home_id: first for home_id, first in links.items() if known[home_id] != first}
    if not changed:
        return
    # A home that joins an earlier one can bring that one back on the market. The user knows the earlier one.
    joined = {first for first in changed.values() if first is not None}
    gone = {
        first for first in joined if (home := read_home(db, first)) and home.status is not Status.FOR_SALE
    }
    db.executemany(
        "UPDATE homes SET same_as = ? WHERE id = ?", [(first, home_id) for home_id, first in changed.items()]
    )
    for first in gone:
        home = read_home(db, first)
        if home and home.status is Status.FOR_SALE:
            add_change(db, first, at, Change(ChangeKind.BACK))


def _store_possible_duplicates(db: sqlite3.Connection, pairs: set[tuple[int, int]]) -> None:
    known = {(row["home_id"], row["other_id"]) for row in db.execute("SELECT * FROM possible_duplicates")}
    db.executemany(
        "DELETE FROM possible_duplicates WHERE home_id = ? AND other_id = ?", sorted(known - pairs)
    )
    db.executemany("INSERT INTO possible_duplicates VALUES (?, ?)", sorted(pairs - known))


def keep_apart(database: Database, home_id: int, clock: Callable[[], datetime]) -> None:
    """The user says that this stored home is another home than the ones that it is combined with."""
    with database.connect() as db:
        others = [
            row["id"]
            for row in db.execute(
                f"SELECT id FROM homes WHERE id IN {MEMBERS} AND id != ?", (home_id, home_id)
            )
        ]
        db.executemany(
            "INSERT OR IGNORE INTO kept_apart VALUES (?, ?)",
            [(min(home_id, other), max(home_id, other)) for other in others],
        )
    combine_homes(database, clock)


def allow_together(database: Database, home_id: int, clock: Callable[[], datetime]) -> None:
    """Take back what `keep_apart` did for this home. The addresses decide again."""
    with database.connect() as db:
        db.execute(
            f"DELETE FROM kept_apart WHERE home_id IN {MEMBERS} OR other_id IN {MEMBERS}", (home_id, home_id)
        )
    combine_homes(database, clock)
