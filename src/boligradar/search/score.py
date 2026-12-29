"""The score of a home: how well it meets the weighted wishes of a search. SPEC.md explains the rules."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import NamedTuple

from boligradar.search.fields import Answer, Field, Group, NotApplicable, Value
from boligradar.search.search import Op, Search, Wish


class Part(NamedTuple):
    """What one wish adds to the score. All numbers are from 0 to 1."""

    wish: Wish
    group: Group
    share: float  # the most that this wish can add
    fulfilment: float | None  # None when the value is unknown. It counts as 0 until we know more.

    @property
    def points(self) -> float:
        return self.share * (self.fulfilment or 0)


class Score(NamedTuple):
    parts: list[Part]  # one for each wish that applies to the home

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


def _shares(search: Search, wishes: Sequence[Wish], fields: Mapping[str, Field]) -> list[float]:
    """The share of each wish. Together they are 1.

    Only groups with wishes count, and a wish shares its group's part with the other wishes there.
    """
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


def score(search: Search, answers: Sequence[Answer], fields: Mapping[str, Field]) -> Score | None:
    """The score from the answer to each scored wish.

    A wish that does not apply to the home has no share, and the others share all points. So an apartment can
    reach 100 without a plot. None when no wish applies, as in a search without wishes.
    """
    applying = [
        (wish, answer)
        for wish, answer in zip(search.scored_wishes, answers, strict=True)
        if not isinstance(answer, NotApplicable)
    ]
    if not applying:
        return None
    shares = _shares(search, [wish for wish, _ in applying], fields)
    return Score(
        [
            Part(wish, fields[wish.field].group, share, None if value is None else fulfilment(wish, value))
            for (wish, value), share in zip(applying, shares, strict=True)
        ]
    )


def fulfilment(wish: Wish, value: Value) -> float:
    """How well a known value meets a wish, from 0 to 1."""
    if not isinstance(value, Decimal):
        if isinstance(value, str) and value in wish.partly:
            return wish.partly[value] / 100
        if isinstance(wish.value, tuple):
            holds = (value in wish.value) == (wish.op is not Op.NOT_IN)
        else:
            holds = value == wish.value
        return float(holds)
    number = float(value)
    if wish.good:
        low, high = (float(end) for end in wish.good)
        zero_low, zero_high = (float(end) for end in wish.zero) if wish.zero else _zeros(low, high)
        if low <= number <= high:
            return 1.0
        return _between(number, zero_low, low) if number < low else _between(number, zero_high, high)
    assert wish.ideal is not None
    assert wish.worst is not None
    return _between(number, float(wish.worst), float(wish.ideal))


def _zeros(low: float, high: float) -> tuple[float, float]:
    """Where a good range falls to no points: at half the lower and double the upper value.

    Below zero, half and double have no meaning. There, the fall is as wide as the range.
    """
    return (low - (high - low), high + (high - low)) if low < 0 else (low / 2, high * 2)


def _between(number: float, zero: float, one: float) -> float:
    """0 at `zero`, 1 at `one`, a straight line between them, and flat beyond them."""
    if zero == one:
        return float(number == one)
    return min(1.0, max(0.0, (number - zero) / (one - zero)))
