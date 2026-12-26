"""What the page about one home shows: everything we know, and where it comes from."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime

from pydantic import BaseModel

from boligradar.app.assess import Costs
from boligradar.app.history import Change, Snapshot, price_history, stated_since
from boligradar.app.note_store import Notes
from boligradar.app.views import ChangeView, FailureView, HomeView, ScoreView
from boligradar.costs.monthly import NOT_COUNTED
from boligradar.model import ParkingKind, Status
from boligradar.search.evaluate import score_of
from boligradar.search.fields import FIELDS, Group, Subject
from boligradar.search.score import Score
from boligradar.search.search import Search


class PartView(BaseModel):
    """What one wish adds to the score, in points of 100."""

    field: str
    most: float
    points: float | None


class GroupScoreView(BaseModel):
    group: Group
    most: float
    points: float
    unknown: float  # points that could still come from unknown values
    parts: list[PartView]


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


class AmountView(BaseModel):
    label: str
    amount: float | None
    needs: str | None = None  # the field without which the amount is unknown
    is_estimate: bool = False


class MaintenanceLineView(BaseModel):
    label: str
    yearly: float
    reason: str


class CostsView(BaseModel):
    """What a home costs with the budget of one search. Amounts are in kr."""

    monthly: list[AmountView]
    monthly_total: float | None
    monthly_known: float
    monthly_missing: list[str]
    not_counted: list[str]
    maintenance: list[MaintenanceLineView]
    maintenance_missing: list[str]  # the fields that we did not know
    loan: float | None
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
                    needs=part.needs,
                    is_estimate=part.is_estimate,
                )
                for part in monthly.parts
            ],
            monthly_total=None if monthly.total is None else float(monthly.total),
            monthly_known=float(monthly.known),
            monthly_missing=monthly.missing,
            not_counted=list(NOT_COUNTED),
            maintenance=[
                MaintenanceLineView(label=line.label, yearly=float(line.yearly), reason=line.reason)
                for line in costs.maintenance.lines
            ],
            maintenance_missing=costs.maintenance.missing,
            loan=float(financing.loan) if financing else None,
            purchase=[
                AmountView(label=cost.label, amount=float(cost.amount), is_estimate=True)
                for cost in (financing.costs if financing else [])
            ],
            mortgage=float(financing.mortgage) if financing else None,
            bank_loan=float(financing.bank_loan) if financing else None,
        )


class PriceView(BaseModel):
    since: datetime
    price: float | None
    status: Status


class ListingView(BaseModel):
    """Where the home is for sale."""

    source: str
    url: str
    own: bool  # whether the source sells the home itself, and so has its details
    agent: str | None
    posted: date | None
    first_seen: datetime


class ParkingView(BaseModel):
    kind: ParkingKind
    area: float | None


class HouseView(HomeView):
    covered_parking: list[ParkingView]  # each garage and carport that the listing states
    score: ScoreView | None
    score_groups: list[GroupScoreView]
    ratings: dict[str, int | None]  # By person. None means "not rated".
    failures: list[FailureView]
    costs: CostsView
    listing: ListingView
    # When we first read each value that the listing states now. Calculated fields are not in it.
    stated_since: dict[str, datetime]
    prices: list[PriceView]
    notes: Notes
    news: list[ChangeView]

    @classmethod
    def build(
        cls,
        search: Search,
        subject: Subject,
        costs: Costs,
        ratings: dict[str, int | None],
        snapshots: Sequence[Snapshot],
        notes: Notes,
        news: Sequence[Change],
    ) -> HouseView:
        score, home = score_of(search, subject), subject.home
        return cls(
            **HomeView.of(subject).model_dump(),
            covered_parking=[
                ParkingView(kind=one.kind, area=None if one.area is None else float(one.area))
                for one in home.fields.covered_parking or ()
            ],
            score=ScoreView.of(score),
            score_groups=_by_group(score),
            ratings=ratings,
            failures=FailureView.all_of(search, subject),
            costs=CostsView.of(costs),
            listing=ListingView(
                source=home.source,
                url=home.url,
                own=home.own,
                agent=home.agent,
                posted=home.fields.posted,
                first_seen=home.first_seen,
            ),
            stated_since={
                key: since
                for key, field in FIELDS.items()
                if field.stated
                and field.stated(home.fields) is not None
                and (since := stated_since(snapshots, field.stated))
            },
            prices=[PriceView(**point._asdict()) for point in price_history(snapshots)],
            notes=notes,
            news=[ChangeView.of(change) for change in news],
        )
