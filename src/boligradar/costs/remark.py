"""What the reader must know about the costs of a home, and no amount can say."""

from __future__ import annotations

from typing import NamedTuple


class Remark(NamedTuple):
    label: str
    text: str
    quotes: tuple[str, ...] = ()  # the words of the listing itself
    is_known: bool = False  # whether we know the amount that the remark is about
