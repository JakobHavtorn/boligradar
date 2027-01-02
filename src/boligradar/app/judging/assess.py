"""Adds what the other modules calculate about a home, so that a search can use it."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import NamedTuple

from boligradar.app.judging.travel_desk import NO_NETWORK, Journeys, TravelDesk
from boligradar.app.storage.assessment_store import AssessmentStore
from boligradar.app.storage.choice_store import ChoiceStore
from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.app.storage.settings import Settings
from boligradar.costs.association import association_remarks
from boligradar.costs.financing import Financing, LoanTerms, finance
from boligradar.costs.heating import NO_HEATING_ESTIMATE, HeatingCost, estimate_heating
from boligradar.costs.home_type import home_type_remarks
from boligradar.costs.maintenance import Maintenance, estimate_maintenance
from boligradar.costs.monthly import NO_HOUSE, MonthlyCost, monthly_cost
from boligradar.costs.owner_cost import OwnerCost, estimate_owner_cost, owner_cost_remarks
from boligradar.costs.remark import Remark
from boligradar.model import Budget, Home, HomeType, PlaceKind, Sentence, TextKey, sentence
from boligradar.search.evaluate import Evaluation, evaluate
from boligradar.search.fields import FIELDS, LONGEST_TRIP, WEEKLY_TRAVEL, Field, Subject, distance_key
from boligradar.search.market import NOBODY, Market
from boligradar.search.search import Search, with_known_fields
from boligradar.travel.nearest import Nearest
from boligradar.travel.trips import Week


class Costs(NamedTuple):
    financing: Financing | None  # None when the price is unknown
    maintenance: Maintenance
    heating: HeatingCost
    monthly: MonthlyCost
    owner_cost: OwnerCost  # our estimate, also when the listing states the owner cost
    remarks: list[Remark]
    terms: LoanTerms  # the loan of the search
    # The year in which the interest-only years end, if we buy today. None without them.
    payment_changes_in: int | None


def costs_of(
    home: Home, budget: Budget, settings: Settings, today: date, price: Decimal | None = None
) -> Costs:
    """`price` counts instead of the asking price."""
    price = home.fields.price if price is None else price
    terms = settings.loan.terms(budget.loan)
    financing = None
    if price is not None:
        financing = finance(home.home_type, price, budget.cash or Decimal(0), terms, settings.purchase)
    maintenance = estimate_maintenance(home, settings.maintenance, today.year)
    payment = financing.payment if financing else None
    heating = estimate_heating(home, settings.heating)
    stated, owner_cost = home.fields.owner_cost, estimate_owner_cost(home, settings.owner_cost)
    monthly = monthly_cost(
        home.home_type,
        payment,
        owner_cost.monthly if stated is None else stated,
        maintenance.monthly,
        heating.monthly,
        counts_heating=budget.counts_heating,
        is_owner_cost_stated=stated is not None,
    )
    remarks = [
        *home_type_remarks(home),
        *owner_cost_remarks(home, owner_cost),
        *association_remarks(home),
    ]
    changes_in = today.year + terms.interest_only_years if terms.interest_only_years else None
    return Costs(financing, maintenance, heating, monthly, owner_cost, remarks, terms, changes_in)


def assess(
    home: Home,
    budget: Budget,
    settings: Settings,
    today: date,
    own_rating: Decimal | None = None,
    market: Market = NOBODY,
    journeys: Journeys = Journeys(NO_NETWORK, None),  # noqa: B008
    fields: Mapping[str, Field] = FIELDS,
) -> Subject:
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
            **_distances(journeys.near),
            **_times(journeys.week),
        },
        at_least={"monthly_cost": costs.monthly.known},
        market=market,
        reasons=_not_for_this_type(home, budget.counts_heating)
        | _no_facts(home, fields)
        | _no_distances(journeys.near)
        | _no_times(journeys.week),
        has_trips=journeys.week is not None,
        fields=fields,
    )


_USE_UNKNOWN = sentence(TextKey.REASON_PLOT_USE_UNKNOWN)


def _not_for_this_type(home: Home, counts_heating: bool) -> dict[str, Sentence]:
    """Why each value is unknown that the type of the home makes unknown."""
    if not home.home_type.has_building:
        no_comparison = dict.fromkeys(("price_vs_similar", "price_vs_postcode"), _USE_UNKNOWN)
        return {"monthly_cost": NO_HOUSE} | (no_comparison if home.fields.is_for_all_year is None else {})
    if home.home_type is not HomeType.HOLIDAY_HOME:
        return {}
    heating = {"heating_cost": NO_HEATING_ESTIMATE}
    if counts_heating:
        return heating | {"monthly_cost": sentence(TextKey.REASON_MONTHLY_HEATING_USE)}
    return heating


def _no_facts(home: Home, fields: Mapping[str, Field]) -> dict[str, Sentence]:
    """Why each fact is unknown that only a text or a photo can state."""
    return {
        key: home.why_no_fact(key, is_own=field.is_own, in_text=field.is_in_text)
        for key, field in fields.items()
        if field.is_only_from_model and key not in home.facts
    }


# Such as the lakes, which an earlier version did not take from the map.
_NOT_ON_MAP = sentence(TextKey.REASON_NOT_ON_MAP)
_NO_WAY = sentence(TextKey.REASON_NO_WAY)


def _distances(near: Nearest | Sentence) -> dict[str, Decimal]:
    if isinstance(near, Sentence):
        return {}
    return {distance_key(kind): Decimal(str(round(place.km, 2))) for kind, place in near.items() if place}


def _no_distances(near: Nearest | Sentence) -> dict[str, Sentence]:
    """Why each distance is unknown."""
    if isinstance(near, Sentence):
        return {distance_key(kind): near for kind in PlaceKind}
    return {
        distance_key(kind): _NO_WAY if kind in near else _NOT_ON_MAP
        for kind in PlaceKind
        if near.get(kind) is None
    }


def _times(week: Week | Sentence | None) -> dict[str, Decimal]:
    if not isinstance(week, Week) or week.minutes is None or week.longest is None:
        return {}
    return {WEEKLY_TRAVEL: Decimal(round(week.minutes)), LONGEST_TRIP: Decimal(round(week.longest))}


def _no_times(week: Week | Sentence | None) -> dict[str, Sentence]:
    reason = week if isinstance(week, Sentence) else week and week.problem
    return dict.fromkeys((WEEKLY_TRAVEL, LONGEST_TRIP), reason) if reason else {}


class Assessor:
    """Assesses homes for a search with everything that the household has set."""

    def __init__(
        self,
        settings: Settings,
        assessments: AssessmentStore,
        homes: HomeStore,
        searches: SearchStore,
        travel: TravelDesk,
        choices: ChoiceStore,
        questions: OwnQuestionStore,
    ) -> None:
        self._questions = questions
        self._travel = travel
        self._choices = choices
        self._settings = settings
        self._assessments = assessments
        self._homes = homes
        self._searches = searches
        self._seen: tuple[list[Home], Market] = ([], NOBODY)  # the homes, and the market that they make

    def assess(
        self,
        homes: Iterable[Home],
        search: Search,
        search_id: int | None,
        fields: Mapping[str, Field] | None = None,
    ) -> list[Subject]:
        """The ratings belong to the stored search `search_id`. Without `fields`, it takes those of now."""
        today = date.today()
        rated = {} if search_id is None else self._assessments.averages(search_id)
        market, homes = self.market(), list(homes)
        chosen = self._choices.all(search_id) if search_id is not None and search.travel.trips else {}
        found = self._travel.look(homes, search.travel, search_id, chosen)
        fields = self._questions.fields() if fields is None else fields
        return [
            assess(
                home,
                search.budget,
                self._settings,
                today,
                rated.get(home.id),
                market,
                found[home.id],
                fields,
            )
            for home in homes
        ]

    def evaluate(
        self,
        homes: Iterable[Home],
        search: Search,
        search_id: int | None,
        fields: Mapping[str, Field] | None = None,
        *,
        hidden: bool = False,
        keep_all: bool = False,
        marks: Mapping[int, Sequence[str]] | None = None,
    ) -> Evaluation:
        """Apply a search. With `hidden`, the matches are the homes that the limits rule out instead.
        With `keep_all`, every home is a match, however the search judges it. `marks` allow sorting by tag.

        The household can remove a question while a search with it is on its way. So who shows the search
        itself gives the `fields` that it was checked with. Without them, a field that is gone does not count.
        """
        if fields is None:
            fields = self._questions.fields()
            search = with_known_fields(search, fields)
        return evaluate(
            search, self.assess(homes, search, search_id, fields), fields, hidden, keep_all, marks
        )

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

    def costs(self, home: Home, search: Search, price: Decimal | None = None) -> Costs:
        return costs_of(home, search.budget, self._settings, date.today(), price)
