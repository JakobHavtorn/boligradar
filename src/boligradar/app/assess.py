"""Adds what the other modules calculate about a home, so that a search can use it."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import NamedTuple

from boligradar.app.settings import Settings
from boligradar.costs.financing import Financing, finance
from boligradar.costs.maintenance import Maintenance, estimate_maintenance
from boligradar.costs.monthly import MonthlyCost, monthly_cost
from boligradar.model import Budget, Home
from boligradar.search.fields import Subject


class Costs(NamedTuple):
    financing: Financing | None
    """None when the price is unknown."""
    maintenance: Maintenance
    monthly: MonthlyCost


def costs_of(home: Home, budget: Budget, settings: Settings, today: date) -> Costs:
    price = home.fields.price
    terms = settings.loan.changed_by(budget.loan)
    financing = None if price is None else finance(price, budget.cash or Decimal(0), terms, settings.purchase)
    maintenance = estimate_maintenance(home, settings.maintenance, today.year)
    payment = financing.payment if financing else None
    return Costs(financing, maintenance, monthly_cost(payment, home.fields.owner_cost, maintenance.monthly))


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
