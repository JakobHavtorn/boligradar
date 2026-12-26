"""Applies a search to homes: which ones pass, in what order, and what each limit does."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from decimal import Decimal
from enum import Enum
from typing import NamedTuple

from boligradar.search.distribution import Distribution, distribution
from boligradar.search.fields import FIELDS, Field, Subject, Value
from boligradar.search.search import IfUnknown, Limit, Op, Search


class Verdict(Enum):
    PASSES = 1
    FAILS = 2
    UNKNOWN = 3


class Match(NamedTuple):
    subject: Subject
    unknown: list[str]
    """The limited fields that are unknown for this home and that the user wants to hear about."""


class LimitEffect(NamedTuple):
    ruled_out: int
    """Homes in the regions that this limit alone rules out."""
    unknown: int


class Evaluation(NamedTuple):
    considered: int
    """Homes of the right type in the regions, before the limits."""
    matches: list[Match]
    regions: list[int]
    """Considered homes in each region, in the same order as in the search."""
    limits: list[LimitEffect]
    """One for each limit, in the same order."""
    distributions: dict[str, Distribution]
    """For each field that the search uses, over the considered homes."""


def evaluate(search: Search, subjects: Iterable[Subject], fields: Mapping[str, Field] = FIELDS) -> Evaluation:
    considered = [subject for subject in subjects if is_considered(search, subject)]
    values = {
        key: [fields[key].read(subject) for subject in considered] for key in {m.field for m in search.must}
    }
    verdicts = [[judge(limit, value) for value in values[limit.field]] for limit in search.must]
    matches = []
    for number, subject in enumerate(considered):
        own = [column[number] for column in verdicts]
        if not any(_rules_out(limit, verdict) for limit, verdict in zip(search.must, own, strict=True)):
            matches.append(Match(subject, _flagged(search.must, own)))
    effects = [
        LimitEffect(sum(_rules_out(limit, verdict) for verdict in column), column.count(Verdict.UNKNOWN))
        for limit, column in zip(search.must, verdicts, strict=True)
    ]
    return Evaluation(
        considered=len(considered),
        matches=_sorted(search, matches, fields),
        regions=[sum(region.contains(one.home) for one in considered) for region in search.regions],
        limits=effects,
        distributions={key: distribution(fields[key], column) for key, column in values.items()},
    )


def is_considered(search: Search, subject: Subject) -> bool:
    if search.home_types and subject.home.home_type not in search.home_types:
        return False
    return not search.regions or any(region.contains(subject.home) for region in search.regions)


def judge(limit: Limit, value: Value | None) -> Verdict:
    """Whether a value passes a limit. An unknown value is never the same as "no"."""
    wanted = limit.value
    if wanted is None or wanted == ():
        return Verdict.PASSES
    if value is None:
        return Verdict.UNKNOWN
    match limit.op:
        case Op.EQUAL:
            passes = value == wanted
        case Op.AT_MOST:
            passes = _number(value) <= _number(wanted)
        case Op.AT_LEAST:
            passes = _number(value) >= _number(wanted)
        case Op.IN:
            passes = isinstance(wanted, tuple) and value in wanted
        case Op.NOT_IN:
            passes = isinstance(wanted, tuple) and value not in wanted
    return Verdict.PASSES if passes else Verdict.FAILS


def _number(value: object) -> Decimal:
    if not isinstance(value, Decimal):
        raise TypeError(f"{value!r} is not a number")
    return value


def _rules_out(limit: Limit, verdict: Verdict) -> bool:
    return verdict is Verdict.FAILS or (verdict is Verdict.UNKNOWN and limit.if_unknown is IfUnknown.EXCLUDE)


def _flagged(limits: tuple[Limit, ...], verdicts: list[Verdict]) -> list[str]:
    flagged = [
        limit.field
        for limit, verdict in zip(limits, verdicts, strict=True)
        if verdict is Verdict.UNKNOWN and limit.if_unknown is IfUnknown.FLAG
    ]
    return list(dict.fromkeys(flagged))


def _sorted(search: Search, matches: list[Match], fields: Mapping[str, Field]) -> list[Match]:
    """In the chosen order. Homes with an unknown value come last, in both directions."""
    field = fields[search.sort.field]

    def position(value: Value) -> Decimal | int | str:
        return field.options.index(value) if isinstance(value, str) and value in field.options else value

    known = [(value, match) for match in matches if (value := field.read(match.subject)) is not None]
    unknown = [match for match in matches if field.read(match.subject) is None]
    known.sort(key=lambda pair: position(pair[0]), reverse=search.sort.descending)
    return [match for _, match in known] + unknown
