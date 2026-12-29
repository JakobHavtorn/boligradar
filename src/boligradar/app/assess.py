"""Adds what the other modules calculate about a home, so that a search can use it."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from typing import NamedTuple

from boligradar.app.home_store import HomeStore
from boligradar.app.rating_store import RatingStore
from boligradar.app.search_store import SearchStore
from boligradar.app.settings import Settings
from boligradar.costs.association import Remark, association_remarks
from boligradar.costs.financing import Financing, finance
from boligradar.costs.heating import HeatingCost, estimate_heating
from boligradar.costs.maintenance import Maintenance, estimate_maintenance
from boligradar.costs.monthly import MonthlyCost, monthly_cost
from boligradar.model import Budget, Home
from boligradar.search.fields import Subject
from boligradar.search.market import NOBODY, Market
from boligradar.search.search import Search


class Costs(NamedTuple):
    financing: Financing | None  # None when the price is unknown
    maintenance: Maintenance
    heating: HeatingCost
    monthly: MonthlyCost
    remarks: list[Remark]  # about the association of an apartment


def costs_of(home: Home, budget: Budget, settings: Settings, today: date) -> Costs:
    price = home.fields.price
    terms = settings.loan.changed_by(budget.loan)
    financing = None if price is None else finance(price, budget.cash or Decimal(0), terms, settings.purchase)
    maintenance = estimate_maintenance(home, settings.maintenance, today.year)
    payment = financing.payment if financing else None
    heating = estimate_heating(home, settings.heating)
    monthly = monthly_cost(
        payment,
        home.fields.owner_cost,
        maintenance.monthly,
        heating.monthly,
        counts_heating=budget.counts_heating,
    )
    return Costs(financing, maintenance, heating, monthly, association_remarks(home))


def assess(
    home: Home,
    budget: Budget,
    settings: Settings,
    today: date,
    own_rating: Decimal | None = None,
    market: Market = NOBODY,
) -> Subject:
    costs = costs_of(home, budget, settings, today)
    return Subject(
        home,
        today,
        calculated={
            "maintenance": costs.maintenance.monthly,
            "heating_cost": costs.heating.monthly,
            "loan": costs.financing.loan if costs.financing else None,
            "monthly_cost": costs.monthly.total,
            "own_rating": own_rating,
        },
        at_least={"monthly_cost": costs.monthly.known},
        market=market,
    )


class Assessor:
    """Assesses homes for a search with everything that the household has set."""

    def __init__(
        self, settings: Settings, ratings: RatingStore, homes: HomeStore, searches: SearchStore
    ) -> None:
        self._settings = settings
        self._ratings = ratings
        self._homes = homes
        self._searches = searches
        self._seen: tuple[list[Home], Market] = ([], NOBODY)  # the homes, and the market that they make

    def assess(self, homes: Iterable[Home], search: Search, search_id: int | None) -> list[Subject]:
        """The ratings belong to the stored search `search_id`."""
        today = date.today()
        rated = {} if search_id is None else self._ratings.averages(search_id)
        market = self.market()
        return [
            assess(home, search.budget, self._settings, today, rated.get(home.id), market) for home in homes
        ]

    def market(self) -> Market:
        """The homes for sale that a collection still checks, because old prices would mislead.

        It stays the same until a home or a search changes, so it can remember its answers.
        """
        homes = self._homes.all()
        seen, market = self._seen
        if homes is not seen:  # The store gives the same list until something in the database changes.
            market = Market(self._searches.followed(homes))
            self._seen = (homes, market)
        return market

    def costs(self, home: Home, search: Search) -> Costs:
        return costs_of(home, search.budget, self._settings, date.today())
