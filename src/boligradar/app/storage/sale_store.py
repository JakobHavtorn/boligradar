"""Stores the earlier sales of a home. All searches share them."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from sqlite3 import Row

from boligradar.app.storage.database import Database
from boligradar.app.storage.home_store import MEMBERS, first_id
from boligradar.model import Sale

_BY_HAND = "by_hand"


class SaleStore:
    """Homes that are combined show all their sales. One that is taken apart again keeps its own."""

    def __init__(self, database: Database) -> None:
        self._database = database

    def of_home(self, home_id: int) -> list[Sale]:
        """The newest first. A sale that two combined homes both have stands once."""
        with self._database.connect() as db:
            rows = db.execute(
                f"SELECT * FROM sales WHERE home_id IN {MEMBERS} ORDER BY date DESC, id",
                (first_id(db, home_id),),
            ).fetchall()
        found: dict[tuple[str, str], Sale] = {}
        for row in rows:
            found.setdefault((row["date"], row["price"]), _sale(row))
        return list(found.values())

    def replace(self, home_id: int, sales: Iterable[Sale]) -> None:
        """Store what the page shows. A sale that is no longer there goes, also from the combined homes."""
        wanted = {(one.date.isoformat(), _text(one.price)): one for one in sales}
        with self._database.connect() as db:
            first = first_id(db, home_id)
            stored = db.execute(f"SELECT * FROM sales WHERE home_id IN {MEMBERS}", (first,)).fetchall()
            for row in stored:
                sale = wanted.get((row["date"], row["price"]))
                if sale is None:
                    db.execute("DELETE FROM sales WHERE id = ?", (row["id"],))
                else:
                    db.execute(
                        "UPDATE sales SET is_normal = ?, note = ? WHERE id = ?",
                        (sale.is_normal, sale.note, row["id"]),
                    )
            known = {(row["date"], row["price"]) for row in stored}
            db.executemany(
                "INSERT INTO sales (home_id, source, date, price, is_normal, note) VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (first, _BY_HAND, when, price, one.is_normal, one.note)
                    for (when, price), one in wanted.items()
                    if (when, price) not in known
                ],
            )


def _sale(row: Row) -> Sale:
    return Sale(
        date=date.fromisoformat(row["date"]),
        price=Decimal(row["price"]),
        is_normal=bool(row["is_normal"]),
        note=row["note"],
    )


def _text(price: Decimal) -> str:
    """The same text for 2000000 and 2000000.00."""
    return f"{price.normalize():f}"
