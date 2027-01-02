"""Finds each home in the address register, and stores the answer."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from boligradar.app.storage.database import Database
from boligradar.model import Address, RegisteredAddress, Sentence, unkeyed
from boligradar.registers.base import Found, PublicRegister, Unavailable

type Addresses = PublicRegister[Address, RegisteredAddress]

# A new address can be missing from the register for a while.
_ASK_AGAIN_AFTER = timedelta(days=30)


def look_up_addresses(
    register: Addresses, database: Database, clock: Callable[[], datetime]
) -> Sentence | None:
    """Look up the homes that need it. Returns why some have to wait for the next time."""
    at = clock()
    waiting = _waiting(database, at)
    if not waiting:
        return None
    problem: Sentence | None = None
    answers = register.lookup(list(waiting.values()))
    with database.connect() as db:
        for (home_id, address), answer in zip(waiting.items(), answers, strict=True):
            if isinstance(answer, Unavailable):
                problem = problem or unkeyed(answer.reason)
                continue
            found = answer.value if isinstance(answer, Found) else None
            db.execute(
                "REPLACE INTO address_lookups VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    home_id,
                    address.street,
                    address.postcode,
                    at.isoformat(),
                    found and found.register_id,
                    found and found.municipality,
                    found and found.latitude,
                    found and found.longitude,
                    found is None or found.is_house_number,
                ),
            )
    return problem


def _waiting(database: Database, at: datetime) -> dict[int, Address]:
    """The homes that we have not looked up, or whose address was not found long ago."""
    with database.connect() as db:
        rows = db.execute(
            """SELECT homes.id, homes.street, homes.postcode, homes.city FROM homes
            LEFT JOIN address_lookups AS known
                ON known.home_id = homes.id AND known.street = homes.street
                AND known.postcode = homes.postcode
            WHERE known.home_id IS NULL OR (known.register_id IS NULL AND known.looked_up < ?)
            ORDER BY homes.id""",
            ((at - _ASK_AGAIN_AFTER).isoformat(),),
        ).fetchall()
    return {
        row["id"]: Address(street=row["street"], postcode=row["postcode"], city=row["city"]) for row in rows
    }
