"""How the homes spread over the values of a field, for the charts in the search editor."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from typing import NamedTuple

from boligradar.search.fields import NOT_APPLICABLE, Answer, Field, Kind, Value, is_known

BARS = 32
_OUTLIERS = 0.02


class Distribution(NamedTuple):
    counts: list[int]  # Homes per bar. A category has one bar per option, a yes/no field has no and yes.
    unknown: int
    not_applicable: int  # homes that cannot have a value, so that no limit or wish judges them by it
    low: Decimal = Decimal(0)
    # The range of a number chart. The outer bars also hold the few homes beyond it.
    high: Decimal = Decimal(0)


def distribution(field: Field, answers: Sequence[Answer]) -> Distribution:
    known = [answer for answer in answers if is_known(answer)]
    unknown, not_applicable = answers.count(None), answers.count(NOT_APPLICABLE)
    if field.kind is not Kind.NUMBER:
        counts = Counter(known)
        options: Sequence[Value] = (False, True) if field.kind is Kind.YES_NO else field.options
        return Distribution([counts[option] for option in options], unknown, not_applicable)
    numbers = sorted(value for value in known if isinstance(value, Decimal))
    low, high = _range(field, numbers)
    bars = [0] * BARS
    width = (high - low) / BARS
    for number in numbers:
        bars[min(BARS - 1, max(0, int((number - low) / width)))] += 1
    return Distribution(bars, unknown, not_applicable, low, high)


def _range(field: Field, numbers: list[Decimal]) -> tuple[Decimal, Decimal]:
    """At least the typical range. A few extreme homes do not stretch the chart."""
    low, high = (Decimal(end) for end in field.typical)
    if numbers:
        skip = int(len(numbers) * _OUTLIERS)
        low, high = min(low, numbers[skip]), max(high, numbers[-1 - skip])
    return (
        (low / field.step).to_integral_value(ROUND_FLOOR) * field.step,
        (high / field.step).to_integral_value(ROUND_CEILING) * field.step,
    )
