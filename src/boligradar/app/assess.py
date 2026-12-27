"""Adds what the other modules calculate about a home, so that a search can use it."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from typing import NamedTuple

from boligradar.app.rating_store import RatingStore
from boligradar.app.settings import Settings
from boligradar.costs.association import Remark, association_remarks
from boligradar.costs.financing import Financing, finance
from boligradar.costs.maintenance import Maintenance, estimate_maintenance
from boligradar.costs.monthly import MonthlyCost, monthly_cost
from boligradar.model import Budget, Home
from boligradar.search.fields import Subject
from boligradar.search.search import Search


class Costs(NamedTuple):
    financing: Financing | None  # None when the price is unknown
    maintenance: Maintenance
    monthly: MonthlyCost
    remarks: list[Remark]  # about the association of an apartment


def costs_of(home: Home, budget: Budget, settings: Settings, today: date) -> Costs:
    price = home.fields.price
    terms = settings.loan.changed_by(budget.loan)
    financing = None if price is None else finance(price, budget.cash or Decimal(0), terms, settings.purchase)
    maintenance = estimate_maintenance(home, settings.maintenance, today.year)
    payment = financing.payment if financing else None
    monthly = monthly_cost(payment, home.fields.owner_cost, maintenance.monthly)
    return Costs(financing, maintenance, monthly, association_remarks(home))


def assess(
    home: Home, budget: Budget, settings: Settings, today: date, own_rating: Decimal | None = None
) -> Subject:
    costs = costs_of(home, budget, settings, today)
    return Subject(
        home,
        today,
        calculated={
            "maintenance": costs.maintenance.monthly,
            "loan": costs.financing.loan if costs.financing else None,
            "monthly_cost": costs.monthly.total,
            "own_rating": own_rating,
        },
        at_least={"monthly_cost": costs.monthly.known},
    )


class Assessor:
    """Assesses homes for a search with everything that the household has set."""

    def __init__(self, settings: Settings, ratings: RatingStore) -> None:
        self._settings = settings
        self._ratings = ratings

    def assess(self, homes: Iterable[Home], search: Search, search_id: int | None) -> list[Subject]:
        """The ratings belong to the stored search `search_id`."""
        today = date.today()
        rated = {} if search_id is None else self._ratings.averages(search_id)
        return [assess(home, search.budget, self._settings, today, rated.get(home.id)) for home in homes]

    def costs(self, home: Home, search: Search) -> Costs:
        return costs_of(home, search.budget, self._settings, date.today())
