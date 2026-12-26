"""What the API sends to the page. Numbers are for display, so exact decimals become plain numbers here."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from boligradar.app.assess import Costs
from boligradar.costs.financing import LoanTerms
from boligradar.costs.monthly import NOT_COUNTED
from boligradar.model import HomeType, LoanType, Status, plain_number
from boligradar.search.distribution import Distribution
from boligradar.search.evaluate import BUDGET_FIELDS, Evaluation, LimitEffect, failures, score_of
from boligradar.search.fields import FIELDS, Field, Group, Kind, Subject, Value
from boligradar.search.municipalities import MUNICIPALITIES
from boligradar.search.score import Score
from boligradar.search.search import OPERATORS, Op, Search

type PlainValue = bool | int | float | str | None


def _plain(value: Value | None) -> PlainValue:
    return plain_number(value) if isinstance(value, Decimal) else value


class FieldView(BaseModel):
    key: str
    label: str
    kind: Kind
    group: Group
    unit: str
    step: float
    low: float
    high: float
    is_estimate: bool
    options: list[str]
    operators: list[Op]

    @classmethod
    def of(cls, field: Field) -> FieldView:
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
            options=list(field.options),
            operators=list(OPERATORS[field.kind]),
        )


class LoanView(BaseModel):
    """The loan that a search uses when it changes nothing."""

    type: LoanType
    term_years: int
    interest_rate: float
    interest_rate_entered: date | None
    tax_rate: float

    @classmethod
    def of(cls, terms: LoanTerms) -> LoanView:
        return cls(
            type=terms.type,
            term_years=terms.term_years,
            interest_rate=float(terms.interest_rate),
            interest_rate_entered=terms.interest_rate_entered,
            tax_rate=float(terms.tax_rate),
        )


class CatalogueView(BaseModel):
    """Everything the page needs to build its forms."""

    fields: list[FieldView]
    municipalities: dict[str, str]
    loan: LoanView

    @classmethod
    def current(cls, loan: LoanTerms) -> CatalogueView:
        return cls(
            fields=[FieldView.of(field) for field in FIELDS.values()],
            municipalities=MUNICIPALITIES,
            loan=LoanView.of(loan),
        )


class SearchView(BaseModel):
    id: int
    search: Search


class HomeView(BaseModel):
    id: int
    street: str
    postcode: str
    city: str
    home_type: HomeType
    status: Status
    values: dict[str, PlainValue]
    """Every field of the registry. None means "not stated"."""

    @classmethod
    def of(cls, subject: Subject) -> HomeView:
        home = subject.home
        return cls(
            id=home.id,
            **home.address.model_dump(),
            home_type=home.home_type,
            status=home.status,
            values={key: _plain(field.read(subject)) for key, field in FIELDS.items()},
        )


class FailureView(BaseModel):
    """A limit that hides a home."""

    field: str
    op: Op
    limit: PlainValue | list[str]
    over_by: float | None

    @classmethod
    def all_of(cls, search: Search, subject: Subject) -> list[FailureView]:
        return [
            cls(
                field=failure.limit.field,
                op=failure.limit.op,
                limit=list(failure.limit.value)
                if isinstance(failure.limit.value, tuple)
                else _plain(failure.limit.value),
                over_by=None if failure.over_by is None else float(failure.over_by),
            )
            for failure in failures(search, subject)
        ]


class PartView(BaseModel):
    """What one wish adds to the score, in points of 100."""

    field: str
    most: float
    points: float | None


class GroupScoreView(BaseModel):
    group: Group
    most: float
    points: float
    unknown: float
    """Points that could still come from unknown values."""
    parts: list[PartView]


class ScoreView(BaseModel):
    """In points of 100. `points` is None when we know nothing about any wish."""

    points: float | None
    best: float

    @classmethod
    def of(cls, score: Score | None) -> ScoreView | None:
        if score is None:
            return None
        return cls(points=None if score.value is None else score.value * 100, best=score.best * 100)


def _by_group(score: Score | None) -> list[GroupScoreView]:
    views = []
    for group in Group:
        parts = [part for part in (score.parts if score else []) if part.group is group]
        if parts:
            views.append(
                GroupScoreView(
                    group=group,
                    most=sum(part.share for part in parts) * 100,
                    points=sum(part.points for part in parts) * 100,
                    unknown=sum(part.share for part in parts if part.fulfilment is None) * 100,
                    parts=[
                        PartView(
                            field=part.wish.field,
                            most=part.share * 100,
                            points=None if part.fulfilment is None else part.points * 100,
                        )
                        for part in parts
                    ],
                )
            )
    return views


class RowView(HomeView):
    score: ScoreView | None
    unknown: list[str]
    """The labels of the limited fields that are unknown for this home."""
    failures: list[FailureView]


class AmountView(BaseModel):
    label: str
    amount: float | None
    is_estimate: bool = False


class CostsView(BaseModel):
    """What a home costs with the budget of one search. Amounts are in kr."""

    monthly: list[AmountView]
    monthly_total: float | None
    monthly_known: float
    monthly_missing: list[str]
    not_counted: list[str]
    purchase: list[AmountView]
    mortgage: float | None
    bank_loan: float | None

    @classmethod
    def of(cls, costs: Costs) -> CostsView:
        monthly, financing = costs.monthly, costs.financing
        return cls(
            monthly=[
                AmountView(
                    label=part.label,
                    amount=None if part.amount is None else float(part.amount),
                    is_estimate=part.is_estimate,
                )
                for part in monthly.parts
            ],
            monthly_total=None if monthly.total is None else float(monthly.total),
            monthly_known=float(monthly.known),
            monthly_missing=monthly.missing,
            not_counted=list(NOT_COUNTED),
            purchase=[
                AmountView(label=cost.label, amount=float(cost.amount), is_estimate=True)
                for cost in (financing.costs if financing else [])
            ],
            mortgage=float(financing.mortgage) if financing else None,
            bank_loan=float(financing.bank_loan) if financing else None,
        )


class HouseView(HomeView):
    score: ScoreView | None
    score_groups: list[GroupScoreView]
    ratings: dict[str, int | None]
    """By person. None means "not rated"."""
    failures: list[FailureView]
    costs: CostsView

    @classmethod
    def with_costs(
        cls, search: Search, subject: Subject, costs: Costs, ratings: dict[str, int | None]
    ) -> HouseView:
        score = score_of(search, subject)
        return cls(
            **HomeView.of(subject).model_dump(),
            score=ScoreView.of(score),
            score_groups=_by_group(score),
            ratings=ratings,
            failures=FailureView.all_of(search, subject),
            costs=CostsView.of(costs),
        )


class DistributionView(BaseModel):
    counts: list[int]
    unknown: int
    low: float
    high: float

    @classmethod
    def of(cls, distribution: Distribution) -> DistributionView:
        return cls(
            counts=distribution.counts,
            unknown=distribution.unknown,
            low=float(distribution.low),
            high=float(distribution.high),
        )


class LimitView(BaseModel):
    ruled_out: int
    unknown: int

    @classmethod
    def of(cls, effect: LimitEffect) -> LimitView:
        return cls(ruled_out=effect.ruled_out, unknown=effect.unknown)


class EvaluationView(BaseModel):
    considered: int
    order: list[int]
    """The ids of all matching homes, in order."""
    rows: list[RowView]
    """The first of them, with their values."""
    regions: list[int]
    limits: list[LimitView]
    """For each limit under "Must have"."""
    budget: dict[str, LimitView]
    """For the limits of the budget, by field."""
    distributions: dict[str, DistributionView]

    @classmethod
    def of(cls, search: Search, evaluation: Evaluation, limit: int) -> EvaluationView:
        return cls(
            considered=evaluation.considered,
            order=[match.subject.home.id for match in evaluation.matches],
            rows=[
                RowView(
                    **HomeView.of(match.subject).model_dump(),
                    score=ScoreView.of(match.score),
                    unknown=[FIELDS[key].label for key in match.unknown],
                    failures=FailureView.all_of(search, match.subject),
                )
                for match in evaluation.matches[:limit]
            ],
            regions=evaluation.regions,
            limits=[LimitView.of(effect) for effect in evaluation.limits[: len(search.must)]],
            budget={
                key: LimitView.of(effect)
                for key, effect in zip(BUDGET_FIELDS, evaluation.limits[len(search.must) :], strict=True)
            },
            distributions={key: DistributionView.of(one) for key, one in evaluation.distributions.items()},
        )
