"""Asks the public registers what the stored searches and homes need."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import NamedTuple

from boligradar.app.address_store import Addresses, look_up_addresses
from boligradar.app.border_store import Borders, look_up_borders
from boligradar.app.database import Database


class Registers(NamedTuple):
    addresses: Addresses
    borders: Borders


def look_up_all(registers: Registers, database: Database, clock: Callable[[], datetime]) -> str | None:
    """Look up everything that has no answer yet. Returns why some of it has to wait for the next time."""
    border_problem = look_up_borders(registers.borders, database, clock)
    return look_up_addresses(registers.addresses, database, clock) or border_problem
