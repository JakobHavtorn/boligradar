"""The score of a home: how well it meets the weighted wishes of a search. SPEC.md explains the rules."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import NamedTuple

from boligradar.search.fields import Field, Group, Value
from boligradar.search.search import Op, Search, Wish


class Part(NamedTuple):
    """What one wish adds to the score. All numbers are from 0 to 1."""

    wish: Wish
    group: Group
    share: float
    """The most that this wish can add."""
    fulfilment: float | None
    """None when the value is unknown. It counts as 0 until we know more."""

    @property
    def points(self) -> float:
        return self.share * (self.fulfilment or 0)


class Score(NamedTuple):
    parts: list[Part]

    @property
    def value(self) -> float | None:
        """None when we know nothing about any wish."""
        if all(part.fulfilment is None for part in self.parts):
            return None
        return sum(part.points for part in self.parts)

    @property
    def best(self) -> float:
        """The score if every unknown wish holds completely."""
        return sum(part.share if part.fulfilment is None else part.points for part in self.parts)


def shares(search: Search, fields: Mapping[str, Field]) -> list[float]:
    """The share of each wish in `search.scored_wishes`. Together they are 1.

    Only groups with wishes count, and a wish shares its group's part with the other wishes there.
    """
    wishes = search.scored_wishes
    groups = [fields[wish.field].group for wish in wishes]
    in_group = {
        group: sum(wish.weight for wish, own in zip(wishes, groups, strict=True) if own is group)
        for group in dict.fromkeys(groups)
    }
    all_groups = sum(search.group_weight(group) for group in in_group)
    return [
        search.group_weight(group) / all_groups * wish.weight / in_group[group]
        for wish, group in zip(wishes, groups, strict=True)
    ]


def score(
    search: Search, wish_shares: Sequence[float], values: Sequence[Value | None], fields: Mapping[str, Field]
) -> Score | None:
    """The score from the value of each scored wish. None for a search without wishes."""
    wishes = search.scored_wishes
    if not wishes:
        return None
    return Score(
        [
            Part(wish, fields[wish.field].group, share, None if value is None else fulfilment(wish, value))
            for wish, share, value in zip(wishes, wish_shares, values, strict=True)
        ]
    )


def fulfilment(wish: Wish, value: Value) -> float:
    """How well a known value meets a wish, from 0 to 1."""
    if not isinstance(value, Decimal):
        if isinstance(wish.value, tuple):
            holds = (value in wish.value) == (wish.op is not Op.NOT_IN)
        else:
            holds = value == wish.value
        return float(holds)
    number = float(value)
    if wish.good:
        low, high = (float(end) for end in wish.good)
        zero_low, zero_high = (float(end) for end in wish.zero) if wish.zero else (low / 2, high * 2)
        if low <= number <= high:
            return 1.0
        return _between(number, zero_low, low) if number < low else _between(number, zero_high, high)
    assert wish.ideal is not None
    assert wish.worst is not None
    return _between(number, float(wish.worst), float(wish.ideal))


def _between(number: float, zero: float, one: float) -> float:
    """0 at `zero`, 1 at `one`, a straight line between them, and flat beyond them."""
    if zero == one:
        return float(number == one)
    return min(1.0, max(0.0, (number - zero) / (one - zero)))
