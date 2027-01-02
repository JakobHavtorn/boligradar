"""What the API sends to the page. Numbers are for display, so exact decimals become plain numbers here."""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import Literal, overload

from pydantic import BaseModel

from boligradar.app.judging.travel_desk import Progress
from boligradar.app.judging.unknown import reasons_of
from boligradar.app.storage.history import Change, ChangeKind
from boligradar.app.storage.label_store import Medium
from boligradar.costs.financing import LoanRates, LoanSettings
from boligradar.extraction.accuracy import Accuracy
from boligradar.model import (
    MOST_INTEREST_ONLY_YEARS,
    HomeType,
    LoanType,
    Point,
    Sentence,
    Status,
    TextKey,
    plain_number,
    sentence,
)
from boligradar.search.distribution import Distribution
from boligradar.search.evaluate import (
    BUDGET_FIELDS,
    Evaluation,
    LimitEffect,
    Match,
    Outside,
    failures,
)
from boligradar.search.fields import Answer, Field, Group, Kind, NotApplicable, Subject, Value, help_parts
from boligradar.search.groups import Grouping, HomeGroup, Median, Membership
from boligradar.search.market import Basis
from boligradar.search.municipalities import MUNICIPALITIES
from boligradar.search.red_flags import red_flags
from boligradar.search.score import Score
from boligradar.search.search import OPERATORS, Op, Search

type KnownValue = bool | int | float | str
type PlainValue = KnownValue | None


@overload
def plain(answer: Value) -> KnownValue: ...
@overload
def plain(answer: Answer) -> PlainValue: ...
def plain(answer: Answer) -> PlainValue:
    """None for an unknown value, and for one that does not apply. The page gets the names of the latter."""
    if isinstance(answer, NotApplicable):
        return None
    return plain_number(answer) if isinstance(answer, Decimal) else answer


# For each fact that a model can find there. All zero when nobody has measured it.
type Measurements = Mapping[Medium, Mapping[str, Accuracy]]
_STATES = {Medium.TEXT: TextKey.ACCURACY_TEXT, Medium.PHOTOS: TextKey.ACCURACY_PHOTOS}


class FieldView(BaseModel):
    key: str
    label: Sentence
    kind: Kind
    group: Group
    unit: str
    step: float
    low: float
    high: float
    is_estimate: bool
    needs: list[str]  # For a calculated value: the fields without which it is unknown.
    options: list[str]
    operators: list[Op]
    is_whole: bool  # whether a number is always whole
    compared_with: Basis | None  # for a percentage above or below other homes
    note: Sentence  # what the user must know to read the value
    help: list[Sentence]  # what it measures, its source, and whether it is an estimate, for choosing it
    is_of_one_type: bool  # whether only one type of home can have a value
    only_in_text: bool  # whether only a model that reads a text can give the value
    accuracy: list[
        Sentence
    ]  # For a value from a model: how often it is right, or that nobody has measured it.
    is_uncertain: bool  # whether a limit can easily hide a home by mistake

    @classmethod
    def of(cls, field: Field, measured: Measurements) -> FieldView:
        media = [one for one in Medium if field.key in measured[one]]
        return cls(
            key=field.key,
            label=field.label,
            kind=field.kind,
            group=field.group,
            unit=field.unit,
            step=float(field.step),
            low=field.typical[0],
            high=field.typical[1],
            is_estimate=field.is_estimate,
            needs=list(field.needs),
            options=list(field.options),
            operators=list(OPERATORS[field.kind]),
            is_whole=field.is_whole,
            compared_with=field.compared_with,
            note=field.note,
            help=list(help_parts(field)),
            is_of_one_type=field.only_for is not None,
            only_in_text=field.is_only_from_model,
            accuracy=[measured[one][field.key].in_words(_STATES[one]) for one in media],
            is_uncertain=not all(measured[one][field.key].is_good for one in media),
        )


class RateView(BaseModel):
    """The rates of one loan type, in percent per year, and where they come from."""

    interest_rate: float
    contribution_rate: float
    interest_only_contribution_rate: float
    entered: date | None
    source: str  # "settings", "search", or the name that the settings give

    @classmethod
    def of(cls, rates: LoanRates) -> RateView:
        return cls(
            interest_rate=float(rates.interest_rate),
            contribution_rate=float(rates.contribution_rate),
            interest_only_contribution_rate=float(rates.interest_only_contribution_rate),
            entered=rates.entered,
            source=rates.source,
        )


class LoanView(BaseModel):
    """The loan that a search uses when it changes nothing, and the rates of each type."""

    type: LoanType
    term_years: int
    interest_only_years: int
    most_interest_only_years: int  # by the rules of Finans Danmark
    rates: dict[LoanType, RateView]
    tax_rate: float
    # Whose yearly limit counts. Above it, the tax value is 8 points lower.
    tax_deduction: Literal["one_person", "couple"]

    @classmethod
    def of(cls, loan: LoanSettings) -> LoanView:
        return cls(
            type=loan.type,
            term_years=loan.term_years,
            interest_only_years=loan.interest_only_years,
            most_interest_only_years=MOST_INTEREST_ONLY_YEARS,
            rates={loan_type: RateView.of(rates) for loan_type, rates in loan.rates.items()},
            tax_rate=float(loan.tax_rate),
            tax_deduction=loan.tax_deduction,
        )


class CatalogueView(BaseModel):
    """Everything the page needs to build its forms."""

    fields: list[FieldView]
    municipalities: dict[str, str]
    loan: LoanView
    people: list[str]  # the household, from the settings

    @classmethod
    def current(
        cls,
        fields: Mapping[str, Field],
        loan: LoanSettings,
        people: Collection[str],
        measured: Measurements,
    ) -> CatalogueView:
        return cls(
            fields=[FieldView.of(field, measured) for field in fields.values()],
            municipalities=MUNICIPALITIES,
            loan=LoanView.of(loan),
            people=list(people),
        )


class SearchView(BaseModel):
    id: int
    search: Search


class ComparisonView(BaseModel):
    """What a percentage beside other homes is based on."""

    others: int


class RedFlagView(BaseModel):
    key: str
    label: Sentence
    reason: tuple[Sentence, ...]


class HomeView(BaseModel):
    id: int
    street: str
    postcode: str
    city: str
    home_type: HomeType
    status: Status
    # The site of the seller has had no page for it in two runs in a row, while an index still lists it.
    perhaps_gone: bool
    # Whether we have read the listing's own page. Until then, an unknown value can still be on it.
    is_read: bool
    read_by_model: bool  # whether a model has read a text or looked at the photos of one of its listings
    # Every field of the registry. None means that it is unknown, or that it is in `not_applicable`.
    values: dict[str, PlainValue]
    estimated: list[str]  # the fields that a listing normally states, and that we estimated for this home
    from_model: list[str]  # the fields whose value a model read in a text or saw in a photo
    from_photo: list[str]  # those of them that it saw in a photo
    not_applicable: list[str]  # the fields that this home cannot have, such as a plot for an apartment
    comparisons: dict[str, ComparisonView]  # for each field that compares the home with others
    reasons: dict[str, Sentence]  # why each unknown value is unknown
    red_flags: list[RedFlagView]

    @classmethod
    def of(cls, subject: Subject) -> HomeView:
        home, fields = subject.home, subject.fields
        values = {key: plain(field.read(subject)) for key, field in fields.items()}
        return cls(
            id=home.id,
            **home.address.model_dump(),
            home_type=home.home_type,
            status=home.status,
            perhaps_gone=home.perhaps_gone is not None,
            is_read=home.is_read,
            read_by_model=any(one.reading or one.photo_reading for one in home.listings),
            values=values,
            estimated=[key for key, field in fields.items() if field.is_filled_by_estimate(subject)],
            from_model=(from_model := [key for key, field in fields.items() if field.is_from_model(subject)]),
            from_photo=[key for key in from_model if home.facts[key].photo],
            not_applicable=[key for key, field in fields.items() if not field.applies_to(subject)],
            comparisons={
                key: ComparisonView(others=len(found.others))
                for key, field in fields.items()
                if field.compared_with and (found := subject.market.compare(home, field.compared_with))
            },
            reasons=reasons_of(subject, fields),
            red_flags=[
                RedFlagView(key=flag.key, label=flag.label, reason=flag.reason) for flag in red_flags(home)
            ],
        )


class FailureView(BaseModel):
    """A limit that hides a home."""

    field: str
    op: Op
    limit: PlainValue | list[str]
    value: PlainValue  # None when it is unknown, and the user hides homes with an unknown value
    is_least: bool  # the full value is unknown, but it is at least `value`

    @classmethod
    def all_of(cls, search: Search, subject: Subject) -> list[FailureView]:
        return [
            cls(
                field=failure.limit.field,
                op=failure.limit.op,
                limit=list(failure.limit.value)
                if isinstance(failure.limit.value, tuple)
                else plain(failure.limit.value),
                value=plain(failure.value),
                is_least=failure.is_least,
            )
            for failure in failures(search, subject)
        ]


class ScoreView(BaseModel):
    """In points of 100. `points` is None when we know nothing about any wish."""

    points: float | None
    best: float

    @classmethod
    def of(cls, score: Score | None) -> ScoreView | None:
        if score is None:
            return None
        return cls(points=None if score.value is None else score.value * 100, best=score.best * 100)


class ChangeView(BaseModel):
    """Something that happened since the last visit."""

    kind: ChangeKind
    amount: float | None  # How much the price went up. Negative when it fell.

    @classmethod
    def of(cls, change: Change) -> ChangeView:
        old, new = change.old_price, change.new_price
        return cls(kind=change.kind, amount=None if old is None or new is None else float(new - old))


class RowView(HomeView):
    news: list[ChangeView]
    score: ScoreView | None  # None for a search without wishes
    may_be_twice: bool  # another home in the database may be the same one
    unknown: list[Sentence]  # what we could not check for this home
    failures: list[FailureView]
    # Why the search does not count this home, such as because its regions no longer hold it. None when
    # it counts. The page shows a chosen home whatever the answer is.
    outside: Outside | None = None

    @classmethod
    def of_match(cls, search: Search, match: Match, news: Sequence[Change]) -> RowView:
        return cls(
            **HomeView.of(match.subject).model_dump(),
            news=[ChangeView.of(change) for change in news],
            score=ScoreView.of(match.score),
            may_be_twice=bool(match.subject.home.possible_duplicates),
            unknown=[match.subject.fields[key].label for key in match.unknown]
            + [sentence(TextKey.MARK_PLACE)] * match.is_place_unknown,
            failures=FailureView.all_of(search, match.subject),
            outside=match.outside,
        )


class PlaceView(BaseModel):
    """What the map needs of a home."""

    id: int
    street: str
    postcode: str
    city: str
    point: Point | None  # None when we do not know where the home is
    score: ScoreView | None
    perhaps_gone: bool  # the map draws these homes pale

    @classmethod
    def of(cls, match: Match) -> PlaceView:
        home = match.subject.home
        position = home.position
        return cls(
            id=home.id,
            **home.address.model_dump(),
            point=position and (position.longitude, position.latitude),
            score=ScoreView.of(match.score),
            perhaps_gone=home.perhaps_gone is not None,
        )


def having_news(matches: Sequence[Match], news: Collection[int]) -> list[Match]:
    return [match for match in matches if match.subject.home.id in news]


class DistributionView(BaseModel):
    counts: list[int]
    unknown: int
    not_applicable: int  # homes that cannot have a value, such as a plot for an apartment
    low: float
    high: float

    @classmethod
    def of(cls, distribution: Distribution) -> DistributionView:
        return cls(
            counts=distribution.counts,
            unknown=distribution.unknown,
            not_applicable=distribution.not_applicable,
            low=float(distribution.low),
            high=float(distribution.high),
        )


class LimitView(BaseModel):
    ruled_out: int
    unknown: int

    @classmethod
    def of(cls, effect: LimitEffect) -> LimitView:
        return cls(ruled_out=effect.ruled_out, unknown=effect.unknown)


class ProgressView(BaseModel):
    """The homes for which we calculate travel times now."""

    done: int
    total: int

    @classmethod
    def of(cls, progress: Progress | None) -> ProgressView | None:
        return progress and cls(done=progress.done, total=progress.total)


class EvaluationView(BaseModel):
    considered: int
    order: list[int]  # the ids of all matching homes, in order
    rows: list[RowView]  # the first of them, with their values
    places: list[PlaceView]  # all of them, in the same order
    gone: list[RowView]  # homes that would fit, and that left the market since the last visit
    news: int  # how many of the matching and gone homes have news
    regions: list[int]
    limits: list[LimitView]  # for each limit under "Must have"
    budget: dict[str, LimitView]  # for the limits of the budget, by field
    distributions: dict[str, DistributionView]
    calculates: ProgressView | None  # When it is there, some distances follow. So ask again.

    @classmethod
    def of(
        cls,
        search: Search,
        evaluation: Evaluation,
        gone: Sequence[Match],
        news: Mapping[int, Sequence[Change]],
        limit: int,
        calculates: Progress | None,
        *,
        only_news: bool,
        homes_only: Collection[int] = (),
    ) -> EvaluationView:
        """`limit` is the number of rows with values. `news` has the changes by home."""

        def row(match: Match) -> RowView:
            return RowView.of_match(search, match, news.get(match.subject.home.id, []))

        with_news = having_news(evaluation.matches, news)
        matches = with_news if only_news else evaluation.matches
        if homes_only:
            matches = [match for match in matches if match.subject.home.id in homes_only]
        return cls(
            considered=evaluation.considered,
            order=[match.subject.home.id for match in matches],
            rows=[row(match) for match in matches[:limit]],
            places=[PlaceView.of(match) for match in matches],
            gone=[row(match) for match in gone],
            news=len(with_news) + len(gone),
            regions=evaluation.regions,
            limits=[LimitView.of(effect) for effect in evaluation.limits[: len(search.must)]],
            budget={
                key: LimitView.of(effect)
                for key, effect in zip(BUDGET_FIELDS, evaluation.limits[len(search.must) :], strict=True)
            },
            distributions={key: DistributionView.of(one) for key, one in evaluation.distributions.items()},
            calculates=ProgressView.of(calculates),
        )


class MedianView(BaseModel):
    field: str
    value: float | None  # None when too few homes have a known value
    known: int
    unknown: int
    not_applicable: int

    @classmethod
    def of(cls, median: Median) -> MedianView:
        value = None if median.value is None else plain_number(median.value)
        return cls(**median._asdict() | {"value": value})


class GroupView(BaseModel):
    """Homes that have something in common, such as a region or a range of build years."""

    key: str
    # Unknown values have a group of their own, and so do homes to which the field does not apply.
    membership: Membership
    value: str | bool | None  # The region, the option, or yes or no.
    low: float | None  # the first number in the group. `high` is the first number above it.
    high: float | None
    considered: int  # homes before the limits
    count: int  # the homes that the page asked for: those that fit, those with news, or the hidden ones
    rows: list[RowView]  # the first of them
    medians: list[MedianView]

    @classmethod
    def of(cls, group: HomeGroup, rows: list[RowView]) -> GroupView:
        return cls(
            key=group.key,
            membership=group.membership,
            value=group.value,
            low=None if group.low is None else float(group.low),
            high=None if group.high is None else float(group.high),
            considered=group.considered,
            count=len(group.matches),
            rows=rows,
            medians=[MedianView.of(median) for median in group.medians],
        )


class GroupingView(BaseModel):
    borders: list[float]
    groups: list[GroupView]
    calculates: ProgressView | None

    @classmethod
    def of(
        cls,
        search: Search,
        grouping: Grouping,
        news: Mapping[int, Sequence[Change]],
        limit: int,
        only: str | None,
        calculates: Progress | None,
    ) -> GroupingView:
        """`limit` is the number of rows in each group. With `only`, just that group has rows."""
        return cls(
            borders=[float(border) for border in grouping.borders],
            calculates=ProgressView.of(calculates),
            groups=[
                GroupView.of(
                    group,
                    [
                        RowView.of_match(search, match, news.get(match.subject.home.id, []))
                        for match in group.matches[: limit if only in (None, group.key) else 0]
                    ],
                )
                for group in grouping.groups
            ],
        )


class DownloadView(BaseModel):
    """A download that runs."""

    done: int  # bytes
    total: int  # 0 until it is known
