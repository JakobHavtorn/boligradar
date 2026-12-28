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
from boligradar.app.travel_desk import NO_NETWORK, TravelDesk
from boligradar.costs.association import association_remarks
from boligradar.costs.financing import Financing, finance
from boligradar.costs.heating import HeatingCost, estimate_heating
from boligradar.costs.maintenance import Maintenance, estimate_maintenance
from boligradar.costs.monthly import MonthlyCost, monthly_cost
from boligradar.costs.owner_cost import OwnerCost, estimate_owner_cost, owner_cost_remarks
from boligradar.costs.remark import Remark
from boligradar.model import Budget, Home, PlaceKind
from boligradar.search.fields import Subject, distance_key
from boligradar.search.market import NOBODY, Market
from boligradar.search.search import Search
from boligradar.travel.nearest import Nearest


class Costs(NamedTuple):
    financing: Financing | None  # None when the price is unknown
    maintenance: Maintenance
    heating: HeatingCost
    monthly: MonthlyCost
    owner_cost: OwnerCost  # our estimate, also when the listing states the owner cost
    remarks: list[Remark]


def costs_of(home: Home, budget: Budget, settings: Settings, today: date) -> Costs:
    price = home.fields.price
    terms = settings.loan.changed_by(budget.loan)
    financing = None if price is None else finance(price, budget.cash or Decimal(0), terms, settings.purchase)
    maintenance = estimate_maintenance(home, settings.maintenance, today.year)
    payment = financing.payment if financing else None
    heating = estimate_heating(home, settings.heating)
    stated, owner_cost = home.fields.owner_cost, estimate_owner_cost(home, settings.owner_cost)
    monthly = monthly_cost(
        payment,
        owner_cost.monthly if stated is None else stated,
        maintenance.monthly,
        heating.monthly,
        counts_heating=budget.counts_heating,
        is_owner_cost_stated=stated is not None,
    )
    remarks = [*owner_cost_remarks(home, owner_cost), *association_remarks(home)]
    return Costs(financing, maintenance, heating, monthly, owner_cost, remarks)


def assess(
    home: Home,
    budget: Budget,
    settings: Settings,
    today: date,
    own_rating: Decimal | None = None,
    market: Market = NOBODY,
    near: Nearest | str = NO_NETWORK,
) -> Subject:
    """`near` has the nearest places, or the reason why we have none."""
    costs = costs_of(home, budget, settings, today)
    return Subject(
        home,
        today,
        calculated={
            "owner_cost": costs.owner_cost.monthly,
            "maintenance": costs.maintenance.monthly,
            "heating_cost": costs.heating.monthly,
            "loan": costs.financing.loan if costs.financing else None,
            "monthly_cost": costs.monthly.total,
            "own_rating": own_rating,
            **_distances(near),
        },
        at_least={"monthly_cost": costs.monthly.known},
        market=market,
        reasons=_no_distances(near),
    )


def _distances(near: Nearest | str) -> dict[str, Decimal]:
    if isinstance(near, str):
        return {}
    return {distance_key(kind): Decimal(str(round(place.km, 2))) for kind, place in near.items() if place}


def _no_distances(near: Nearest | str) -> dict[str, str]:
    """Why each distance is unknown."""
    if isinstance(near, str):
        return {distance_key(kind): near for kind in PlaceKind}
    return {distance_key(kind): "we found no way to one" for kind, place in near.items() if place is None}


class Assessor:
    """Assesses homes for a search with everything that the household has set."""

    def __init__(
        self,
        settings: Settings,
        ratings: RatingStore,
        homes: HomeStore,
        searches: SearchStore,
        travel: TravelDesk,
    ) -> None:
        self._travel = travel
        self._settings = settings
        self._ratings = ratings
        self._homes = homes
        self._searches = searches
        self._seen: tuple[list[Home], Market] = ([], NOBODY)  # the homes, and the market that they make

    def assess(self, homes: Iterable[Home], search: Search, search_id: int | None) -> list[Subject]:
        """The ratings belong to the stored search `search_id`."""
        today = date.today()
        rated = {} if search_id is None else self._ratings.averages(search_id)
        market, homes = self.market(), list(homes)
        near = self._travel.nearest(homes)
        return [
            assess(home, search.budget, self._settings, today, rated.get(home.id), market, near[home.id])
            for home in homes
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
