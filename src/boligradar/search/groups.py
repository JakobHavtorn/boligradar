"""Divides the homes of a search into groups, with the medians of each group."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from statistics import median, quantiles
from typing import NamedTuple

from boligradar.search.evaluate import Match, is_considered
from boligradar.search.fields import (
    FIELDS,
    NOT_APPLICABLE,
    WEEKLY_TRAVEL,
    Answer,
    Field,
    Kind,
    Subject,
    Value,
    is_known,
)
from boligradar.search.search import TAG, Region, Search

REGION = "region"  # what to group by, beside the keys of the fields and `TAG`
MOST_BORDERS = 3  # A number has at most 4 groups, because 4 columns fit beside each other.
MEDIANS = (
    "price_per_m2",
    "plot_price_per_m2",
    "price",
    "monthly_cost",
    WEEKLY_TRAVEL,
    "living_area",
    "plot_size",
    "days_on_market",
)
LEAST_KNOWN = 3  # A median of fewer homes says more about one home than about the group.


class Membership(StrEnum):
    """Why a home is in a group."""

    KNOWN = "known"
    UNKNOWN = "unknown"
    NOT_APPLICABLE = "not_applicable"


class Median(NamedTuple):
    field: str
    value: Decimal | None  # None when it is known for too few homes
    known: int
    unknown: int
    not_applicable: int


class HomeGroup(NamedTuple):
    key: str  # names the group in the address of the page
    membership: Membership
    # The region, the option, or yes or no. None for a range, and when it is not known.
    value: str | bool | None
    low: Decimal | None  # For a range: the first number in it. None when it has no lower end.
    high: Decimal | None  # For a range: the first number above it.
    considered: int  # homes before the limits
    matches: list[Match]  # in the order of the search
    medians: list[Median]  # of the matches


class Grouping(NamedTuple):
    borders: list[Decimal]  # for a number: where one group ends and the next one starts
    groups: list[HomeGroup]


type _Holds = Callable[[Subject, Answer], bool]


class _Group(NamedTuple):
    """A group before we know its homes."""

    value: str | bool | None
    low: Decimal | None
    high: Decimal | None
    holds: _Holds


def problem_with(by: str, borders: Sequence[Decimal], fields: Mapping[str, Field] = FIELDS) -> str | None:
    """Why homes cannot be grouped like this."""
    if by not in (REGION, TAG) and by not in fields:
        return f"there is no field {by}"
    if borders and (by not in fields or fields[by].kind is not Kind.NUMBER):
        return "only a number has borders"
    if len(borders) > MOST_BORDERS:
        return f"there are more than {MOST_BORDERS} borders"
    return None


def group_homes(
    search: Search,
    subjects: Iterable[Subject],
    matches: Sequence[Match],
    by: str,
    borders: Sequence[Decimal] = (),
    fields: Mapping[str, Field] = FIELDS,
    marks: Mapping[int, Sequence[str]] | None = None,
) -> Grouping:
    """`matches` are the homes to show, out of `subjects`. Without `borders`, a number gets round ones.

    With `by` == TAG, `marks` names the marks of each home, such as its tags. A home with several marks is
    in several groups, and one with none is in a group of its own.
    """
    considered = [subject for subject in subjects if is_considered(search, subject)]
    medians = _medians_of(search, considered, fields)
    if by == TAG:
        return _by_marks(considered, matches, marks or {}, medians)
    field = fields.get(by)
    answers = {one.home.id: field.read(one) if field else None for one in considered}
    borders = sorted(set(borders))
    if field and field.kind is Kind.NUMBER and not borders:
        shown = [answers[match.subject.home.id] for match in matches] or list(answers.values())
        borders = round_borders([one for one in shown if isinstance(one, Decimal)], field.is_whole)
    made = _by_region(search) if field is None else _by_value(field, borders)

    groups, placed = [], set()
    for number, group in enumerate(made):
        inside = {one.home.id for one in considered if group.holds(one, answers[one.home.id])}
        placed |= inside
        # A yes/no or category group without homes says nothing. A region or a range is the user's own.
        if inside or group.low is not None or group.high is not None or field is None:
            groups.append(_filled(str(number), Membership.KNOWN, group, inside, matches, medians))
    rest = answers.keys() - placed
    others = {key for key in rest if answers[key] is NOT_APPLICABLE}
    nothing = _Group(None, None, None, lambda *_: False)
    for membership, inside in (
        (Membership.UNKNOWN, rest - others),
        (Membership.NOT_APPLICABLE, others),
    ):
        if inside:
            groups.append(_filled(membership.value, membership, nothing, inside, matches, medians))
    return Grouping(list(borders), groups)


def _medians_of(search: Search, considered: Sequence[Subject], fields: Mapping[str, Field]) -> list[Field]:
    """The fields whose medians each group shows, such as the price per m²."""
    return [
        fields[name]
        for name in MEDIANS
        if (name != WEEKLY_TRAVEL or search.travel.trips)
        and (not considered or any(fields[name].read(one) is not NOT_APPLICABLE for one in considered))
    ]


def _by_marks(
    considered: Sequence[Subject],
    matches: Sequence[Match],
    marks: Mapping[int, Sequence[str]],
    medians: Sequence[Field],
) -> Grouping:
    """One group for each mark, such as a tag, and one for the homes without any."""

    def holds(name: str) -> _Holds:
        return lambda subject, _: name in marks.get(subject.home.id, ())

    made = [
        _Group(name, None, None, holds(name))
        for name in sorted({one for own in marks.values() for one in own})
    ]
    groups, placed = [], set()
    for number, group in enumerate(made):
        inside = {one.home.id for one in considered if group.holds(one, None)}
        placed |= inside
        if inside:
            groups.append(_filled(str(number), Membership.KNOWN, group, inside, matches, medians))
    without = {one.home.id for one in considered} - placed
    nothing = _Group(None, None, None, lambda *_: False)
    if without:
        groups.append(_filled("", Membership.UNKNOWN, nothing, without, matches, medians))
    return Grouping([], groups)


def _by_region(search: Search) -> list[_Group]:
    def holder(region: Region) -> _Holds:
        return lambda subject, _: region.contains(subject.home) is True

    return [_Group(region.name, None, None, holder(region)) for region in search.regions]


def _by_value(field: Field, borders: Sequence[Decimal]) -> list[_Group]:
    def equal_to(option: Value) -> _Holds:
        return lambda _, answer: answer == option

    def between(low: Decimal | None, high: Decimal | None) -> _Holds:
        return lambda _, answer: (
            isinstance(answer, Decimal) and (low is None or answer >= low) and (high is None or answer < high)
        )

    if field.kind is Kind.NUMBER:
        ends = zip([None, *borders], [*borders, None], strict=True)
        return [_Group(None, low, high, between(low, high)) for low, high in ends]
    options: Sequence[str | bool] = (True, False) if field.kind is Kind.YES_NO else field.options
    return [_Group(option, None, None, equal_to(option)) for option in options]


def _filled(
    key: str,
    membership: Membership,
    group: _Group,
    inside: set[int],
    matches: Sequence[Match],
    medians: Sequence[Field],
) -> HomeGroup:
    own = [match for match in matches if match.subject.home.id in inside]
    values = [_median(field, own) for field in medians]
    return HomeGroup(key, membership, group.value, group.low, group.high, len(inside), own, values)


def _median(field: Field, matches: Sequence[Match]) -> Median:
    answers = [field.read(match.subject) for match in matches]
    known = [answer for answer in answers if is_known(answer) and isinstance(answer, Decimal)]
    return Median(
        field.key,
        median(known) if len(known) >= LEAST_KNOWN else None,
        len(known),
        answers.count(None),
        answers.count(NOT_APPLICABLE),
    )


def round_borders(numbers: Sequence[Decimal], is_whole: bool) -> list[Decimal]:
    """Round numbers that divide the homes into groups of about the same size."""
    different = sorted(set(numbers))
    if len(different) < 2:
        return []
    if is_whole and len(different) <= MOST_BORDERS + 1 and different[-1] - different[0] <= MOST_BORDERS + 1:
        return different[1:]  # A group for each number, such as 1, 2 and 3 floors.
    quarters = quantiles(numbers, n=MOST_BORDERS + 1, method="inclusive")
    # A little more than the distance between two borders. So 100, 150 and 200 come before 100, 160 and 200.
    step = _round_step((quarters[-1] - quarters[0] or different[-1] - different[0]) * Decimal("0.6"))
    if is_whole:
        step = max(step, Decimal(1))
    rounded = {(quarter / step).to_integral_value(ROUND_HALF_UP) * step for quarter in quarters}
    # Every border has homes on both sides.
    borders = sorted(border for border in rounded if different[0] < border <= different[-1])
    return borders or different[1 : MOST_BORDERS + 1]


def _round_step(most: Decimal) -> Decimal:
    """The largest of 1, 2, 5, 10, 20, 50 and so on that is not above `most`. It can be a fraction too."""
    power = Decimal(1).scaleb(most.adjusted())
    return next(power * digit for digit in (5, 2, 1) if power * digit <= most)
