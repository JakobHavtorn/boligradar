"""Stores the local shops of the chains, the address of each, and when we last read its page."""

from __future__ import annotations

from collections.abc import Collection
from datetime import datetime, timedelta
from sqlite3 import Row
from typing import NamedTuple

from boligradar.app.storage.database import Database
from boligradar.model import ListingId, ListingShop, Shop, ShopFacts

FRESH_FOR = timedelta(days=90)  # how long the page of a shop counts as read


class StoredShop(NamedTuple):
    """A shop of the table, with its place in it."""

    id: int
    shop: Shop


class ShopStore:
    """The shops that listings name, one row for each shop of each chain."""

    def __init__(self, database: Database) -> None:
        self._database = database

    def named_by(self, listing: ListingId, shop: ListingShop | None, at: datetime) -> StoredShop | None:
        """Set the shop of this listing to what its page states, and return the shop when its page is due.

        `shop` is None when the pages of the source name no shop: the listing then keeps no shop. A shop
        with a link needs its page once, and again after `FRESH_FOR`. A shop whose listing names no link
        never does, and its address stays missing.
        """
        with self._database.connect() as db:
            if shop is None:
                db.execute(
                    "UPDATE listings SET shop_id = NULL WHERE source = ? AND external_id = ?",
                    (listing.source, listing.external_id),
                )
                return None
            key = shop.number or shop.link
            if key is None:
                raise ValueError(f"a shop of {listing.source} has neither a number nor a link")
            db.execute(
                """INSERT INTO shops (agent, key, number, link, name) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(agent, key) DO UPDATE SET
                    number = coalesce(excluded.number, shops.number),
                    link = coalesce(excluded.link, shops.link),
                    name = coalesce(excluded.name, shops.name)""",
                (listing.source, key, shop.number, shop.link, shop.name),
            )
            row = db.execute(
                "SELECT * FROM shops WHERE agent = ? AND key = ?", (listing.source, key)
            ).fetchone()
            assert row is not None
            db.execute(
                "UPDATE listings SET shop_id = ? WHERE source = ? AND external_id = ?",
                (row["id"], listing.source, listing.external_id),
            )
            if not row["link"] or ((read := _read_at(row)) is not None and at - read < FRESH_FOR):
                return None
            return StoredShop(row["id"], _shop(row))

    def read_page(self, shop_id: int, facts: ShopFacts | None, at: datetime) -> None:
        """Store what the page of the shop states. None means that we could not read it.

        A read that fails counts as a read too, so a page that is down waits `FRESH_FOR` for the next try.
        """
        with self._database.connect() as db:
            if facts is None:
                db.execute("UPDATE shops SET read_at = ? WHERE id = ?", (at.isoformat(), shop_id))
                return
            db.execute(
                """UPDATE shops SET name = coalesce(?, name), email = ?, read_at = ? WHERE id = ?""",
                (facts.name, facts.email, at.isoformat(), shop_id),
            )

    def due(self, agents: Collection[str], at: datetime) -> list[StoredShop]:
        """The shops of these chains whose page is due to be read again.

        A shop that we never read counts as due, so a page whose first read failed gets another try. A
        shop whose listing names no link is never due: it has no page to read.
        """
        with self._database.connect() as db:
            rows = db.execute(
                f"""SELECT * FROM shops WHERE agent IN ({", ".join("?" * len(agents))})
                AND link IS NOT NULL AND (read_at IS NULL OR read_at < ?) ORDER BY id""",
                (*agents, (at - FRESH_FOR).isoformat()),
            ).fetchall()
        return [StoredShop(row["id"], _shop(row)) for row in rows]


def _shop(row: Row) -> Shop:
    return Shop(
        agent=row["agent"],
        number=row["number"],
        link=row["link"],
        name=row["name"],
        email=row["email"],
        read=_read_at(row),
    )


def _read_at(row: Row) -> datetime | None:
    return datetime.fromisoformat(row["read_at"]) if row["read_at"] else None
