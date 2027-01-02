"""Applies a search to homes: which ones pass, in what order, and what each limit does."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal
from enum import Enum
from typing import Literal, NamedTuple

from boligradar.model import IfUnknown, PerhapsGone
from boligradar.search.distribution import Distribution, distribution
from boligradar.search.fields import FIELDS, Answer, Field, NotApplicable, Subject, Value, is_known
from boligradar.search.score import Score, score
from boligradar.search.search import BEST_SCORE, SCORE, TAG, Limit, Op, Search, Sort

OUTSIDE_REGIONS = "regions"  # why the search does not count a home: its regions do not hold it
OUTSIDE_HOME_TYPES = "home_type"  # ... or it does not ask for the type of the home
type Outside = Literal["regions", "home_type"]  # the two values above, for the API to state


class Verdict(Enum):
    PASSES = 1
    FAILS = 2
    UNKNOWN = 3
    NOT_APPLICABLE = 4  # The limit rules only on homes that can have the value, so this home passes.


class Failure(NamedTuple):
    """A limit that rules a home out."""

    limit: Limit
    # What the home has. None when it is unknown, and the user hides homes with an unknown value.
    value: Value | None
    # The full value is unknown, but the parts that we do know are already over the limit.
    is_least: bool = False


class Match(NamedTuple):
    subject: Subject
    score: Score | None  # None for a search without wishes
    # The limited fields that are unknown for this home and that the user wants to hear about.
    unknown: list[str]
    is_place_unknown: bool  # The home may be outside the drawn region that it counts for.
    outside: str | None = None  # why the search does not count this home. None when it does


class LimitEffect(NamedTuple):
    ruled_out: int  # homes in the regions that this limit alone rules out
    unknown: int


class Evaluation(NamedTuple):
    considered: int  # homes of the right type in the regions, before the limits
    matches: list[Match]
    regions: list[int]  # considered homes in each region, in the same order as in the search
    limits: list[LimitEffect]  # one for each limit in `all_limits`, in the same order
    # For every field, so that the page can show how many homes have a known value. Over the considered homes.
    distributions: dict[str, Distribution]


BUDGET_FIELDS = ("loan", "monthly_cost")


def all_limits(search: Search) -> tuple[Limit, ...]:
    """The limits under "Must have", then the limits of the budget: one for each of `BUDGET_FIELDS`."""
    budget = search.budget
    values = (budget.max_loan, budget.max_monthly_cost)
    return search.must + tuple(
        Limit(field=key, op=Op.AT_MOST, value=value, if_unknown=budget.if_unknown)
        for key, value in zip(BUDGET_FIELDS, values, strict=True)
    )


def evaluate(
    search: Search,
    subjects: Iterable[Subject],
    fields: Mapping[str, Field] = FIELDS,
    hidden: bool = False,
    keep_all: bool = False,
    marks: Mapping[int, Sequence[str]] | None = None,
) -> Evaluation:
    """Apply a search. With `hidden`, the matches are the homes that the limits rule out instead.

    With `keep_all`, every home is a match, however the limits, the regions or the home types judge it.
    `marks` names the marks of each home, such as its tags, so that the search can sort by them.
    """
    limits = all_limits(search)
    considered = [
        subject
        for subject in subjects
        if keep_all or (is_considered(search, subject) and not hides(search, subject))
    ]
    wishes = search.scored_wishes
    keys = dict.fromkeys(
        [limit.field for limit in limits] + [wish.field for wish in search.wishes] + list(fields)
    )
    values = {key: [fields[key].read(subject) for subject in considered] for key in keys}
    verdicts = [
        [judge(limit, value, one) for value, one in zip(values[limit.field], considered, strict=True)]
        for limit in limits
    ]
    matches = []
    for number, subject in enumerate(considered):
        own = [column[number] for column in verdicts]
        if (
            keep_all
            or any(_rules_out(limit, verdict) for limit, verdict in zip(limits, own, strict=True)) == hidden
        ):
            wished = [values[wish.field][number] for wish in wishes]
            own_score = score(search, wished, fields)
            matches.append(
                Match(
                    subject,
                    own_score,
                    _flagged(limits, own),
                    _is_place_unknown(search, subject),
                    outside=why_outside(search, subject),
                )
            )
    effects = [
        LimitEffect(
            ruled_out=sum(_rules_out(limit, verdict) for verdict in column),
            unknown=column.count(Verdict.UNKNOWN),
        )
        for limit, column in zip(limits, verdicts, strict=True)
    ]
    return Evaluation(
        considered=len(considered),
        matches=_sorted(search, matches, fields, marks),
        regions=[sum(region.contains(one.home) is True for one in considered) for region in search.regions],
        limits=effects,
        distributions={key: distribution(fields[key], column) for key, column in values.items()},
    )


def failures(search: Search, subject: Subject) -> list[Failure]:
    """The limits that rule this home out, with the value of the home."""
    found = []
    for limit in all_limits(search):
        value = subject.fields[limit.field].read(subject)
        verdict = judge(limit, value, subject)
        if isinstance(value, NotApplicable) or not _rules_out(limit, verdict):
            continue
        if value is None and verdict is Verdict.FAILS:
            found.append(Failure(limit, subject.at_least[limit.field], is_least=True))
        else:
            found.append(Failure(limit, value))
    return found


def is_considered(search: Search, subject: Subject) -> bool:
    return why_outside(search, subject) is None


def hides(search: Search, subject: Subject) -> bool:
    """Whether the search hides a home that is perhaps no longer for sale.

    A home that the user chose by its tag still shows, however the search judges it.
    """
    return search.perhaps_gone is PerhapsGone.HIDE and subject.home.perhaps_gone is not None


def why_outside(search: Search, subject: Subject) -> str | None:
    """Why the search does not count this home among its homes. None when it does.

    A home whose place we do not know stays, with a mark, because a region may still hold it.
    """
    if subject.home.home_type not in search.home_types:
        return OUTSIDE_HOME_TYPES
    if search.regions and not any(region.contains(subject.home) is not False for region in search.regions):
        return OUTSIDE_REGIONS
    return None


def _is_place_unknown(search: Search, subject: Subject) -> bool:
    return bool(search.regions) and not any(region.contains(subject.home) for region in search.regions)


def judge(limit: Limit, value: Answer, subject: Subject) -> Verdict:
    """Whether a value passes a limit. An unknown value is never the same as "no"."""
    wanted = limit.value
    if wanted is None or wanted == ():
        return Verdict.PASSES
    if isinstance(value, NotApplicable):
        return Verdict.NOT_APPLICABLE
    if value is None:
        least = subject.at_least.get(limit.field)
        is_over = limit.op is Op.AT_MOST and least is not None and least > _number(wanted)
        return Verdict.FAILS if is_over else Verdict.UNKNOWN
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


def score_of(search: Search, subject: Subject) -> Score | None:
    """The score of one home."""
    fields = subject.fields
    return score(search, [fields[wish.field].read(subject) for wish in search.scored_wishes], fields)


def _sorted(
    search: Search,
    matches: list[Match],
    fields: Mapping[str, Field],
    marks: Mapping[int, Sequence[str]] | None = None,
) -> list[Match]:
    """In the chosen order. Homes without a known value or a score come last, in both directions."""
    sort = search.sort
    if sort.field in (SCORE, BEST_SCORE):
        # The user can remove the last wish while the list sorts by score.
        sort = sort if search.scored_wishes else Sort()

    def position(match: Match) -> Decimal | float | str | None:
        if sort.field in (SCORE, BEST_SCORE):
            if match.score is None or match.score.value is None:
                return None
            return match.score.value if sort.field == SCORE else match.score.best
        if sort.field == TAG:
            own = marks.get(match.subject.home.id, ()) if marks else ()
            return min(own, default=None)  # the alphabetically first mark decides
        field = fields[sort.field]
        value = field.read(match.subject)
        if not is_known(value):
            return None
        return field.options.index(value) if isinstance(value, str) and value in field.options else value

    known = [(place, match) for match in matches if (place := position(match)) is not None]
    unknown = [match for match in matches if position(match) is None]
    known.sort(key=lambda pair: pair[0], reverse=sort.descending)
    return [match for _, match in known] + unknown
