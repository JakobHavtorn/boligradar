"""What the API sends to the page. Numbers are for display, so exact decimals become plain numbers here."""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel

from boligradar.model import HomeType, Status
from boligradar.search.distribution import Distribution
from boligradar.search.evaluate import Evaluation, LimitEffect
from boligradar.search.fields import FIELDS, Field, Group, Kind, Subject, Value
from boligradar.search.municipalities import MUNICIPALITIES
from boligradar.search.search import OPERATORS, Op, Search, plain_number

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


class CatalogueView(BaseModel):
    """Everything the page needs to build its forms."""

    fields: list[FieldView]
    municipalities: dict[str, str]

    @classmethod
    def current(cls) -> CatalogueView:
        return cls(fields=[FieldView.of(field) for field in FIELDS.values()], municipalities=MUNICIPALITIES)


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


class RowView(HomeView):
    unknown: list[str]
    """The labels of the limited fields that are unknown for this home."""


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
    distributions: dict[str, DistributionView]

    @classmethod
    def of(cls, evaluation: Evaluation, limit: int) -> EvaluationView:
        return cls(
            considered=evaluation.considered,
            order=[match.subject.home.id for match in evaluation.matches],
            rows=[
                RowView(
                    **HomeView.of(match.subject).model_dump(),
                    unknown=[FIELDS[key].label for key in match.unknown],
                )
                for match in evaluation.matches[:limit]
            ],
            regions=evaluation.regions,
            limits=[LimitView.of(effect) for effect in evaluation.limits],
            distributions={key: DistributionView.of(one) for key, one in evaluation.distributions.items()},
        )
