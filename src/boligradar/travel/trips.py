"""The weekly travel time of a household from one home, over its trips."""

from __future__ import annotations

import itertools
import math
from collections import ChainMap
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import date, datetime, time, timedelta
from functools import cache
from typing import NamedTuple

from boligradar.model import (
    HOME,
    Point,
    Sentence,
    StopPlace,
    TextKey,
    Travel,
    TravelMode,
    Trip,
    in_english,
    sentence,
)
from boligradar.travel.distance import distance_km
from boligradar.travel.nearest import Nearest
from boligradar.travel.places import Place, Places
from boligradar.travel.router import ANY_BIKE, Leg, Mode, Router

_NEAR = 20  # The places that we look at for one that is on the way, by their detour in a straight line.
_PAIRS = 40  # When two such places depend on each other: the pairs that we calculate routes for.
_MODES = {TravelMode.BIKE: Mode.BIKE, TravelMode.CAR: Mode.CAR, TravelMode.WALK: Mode.WALK}
_ANY_DAY = date(2000, 1, 3)  # to count the minutes between two times of one day


class Question(NamedTuple):
    """A leg that the route planner must calculate."""

    start: Point
    end: Point
    mode: Mode
    bike_speed: float  # 0 when the leg is not by bike, so that another speed needs no new route
    arrive_by: time | None = None  # by public transport only


class Way(NamedTuple):
    """A whole trip with one mode."""

    mode: Mode
    minutes: float  # one time, with the minutes to park and walk, or to wait for the next line
    km: float
    ferry: bool
    leaves: time | None = None  # by public transport: the last time to leave from the first stop
    walk_only: bool = False  # by public transport: no line is faster than the walks


class Journey(NamedTuple):
    """A trip from one home."""

    trip: Trip
    stops: list[Point]
    way: Way | None  # None when there is no route

    @property
    def weekly(self) -> float:
        """In minutes for all people together."""
        return self.way.minutes * float(self.trip.times_per_week) * len(self.trip.people) if self.way else 0


class Week(NamedTuple):
    journeys: list[Journey]
    chosen: dict[str, Place]  # the automatic places, by name

    @property
    def problem(self) -> Sentence | None:
        """Why the time is unknown."""
        lost = [journey.trip.name for journey in self.journeys if journey.way is None]
        return sentence(TextKey.REASON_NO_ROUTE, lost[0]) if lost else None

    @property
    def minutes(self) -> float | None:
        return None if self.problem else sum(journey.weekly for journey in self.journeys)

    @property
    def longest(self) -> float | None:
        """The minutes of the longest trip, one time."""
        return None if self.problem else max(one.way.minutes for one in self.journeys if one.way)


class CannotPlan(Exception):
    """The trips cannot be planned, such as when a place is missing. `why` is for the user."""

    def __init__(self, why: Sentence) -> None:
        super().__init__(in_english(why))
        self.why = why


class _Missing(Exception):
    def __init__(self, questions: Sequence[Question]) -> None:
        super().__init__()
        self.questions = questions


type Known = Mapping[Question, Leg | None]
type Choice = dict[str, Place]  # the automatic places, by name


class Planner:
    """Plans the trips from one home. It needs the nearest places, and then the legs that are `missing`."""

    def __init__(
        self,
        travel: Travel,
        home: Point,
        near: Nearest,
        places: Places,
        choice: Choice | None = None,
        *,
        timetables: bool = False,
    ) -> None:
        """`choice` has the automatic places that the user chose for this home. Without `timetables`, a trip
        by public transport cannot be planned."""
        if not timetables and any(trip.mode is TravelMode.TRANSIT for trip in travel.trips):
            raise CannotPlan(sentence(TextKey.REASON_NO_TIMETABLES))
        self._places = places
        self._travel = travel
        self._points = {HOME: home}
        self._settled: Choice = {}
        used = {stop for trip in travel.trips for stop in trip.stops}
        on_the_way = []
        for place in travel.places:
            if place.name not in used:
                continue
            own = choice.get(place.name) if choice else None
            if own and own.kind is place.kind:
                self._settled[place.name] = own
                self._points[place.name] = own.point
            elif place.point:
                self._points[place.name] = place.point
            elif place.in_district:
                # The caller puts the school of the district in `choice`, when it finds it on the map.
                raise CannotPlan(sentence(TextKey.REASON_NO_SCHOOL_ON_MAP, place.name))
            elif place.on_the_way:
                on_the_way.append(place)
            elif place.kind:
                found = near[place.kind]
                if found is None or found.point is None:
                    raise CannotPlan(sentence(TextKey.REASON_NO_WAY_TO, place.name))
                self._settled[place.name] = Place(place.kind, found.name, found.point)
                self._points[place.name] = found.point
        self._groups = [
            (trips, (self._choices(trips, [place for place in on_the_way if place.name in names])))
            for names, trips in _together([place.name for place in on_the_way], travel.trips)
        ]

    def _choices(self, trips: Sequence[Trip], on_the_way: Sequence[StopPlace]) -> list[Choice]:
        """Every combination of the automatic places that is worth a calculation."""
        lists = []
        for place in on_the_way:
            found = self.candidates(place, _NEAR, trips)
            if not found:
                raise CannotPlan(sentence(TextKey.REASON_NO_WAY_TO, place.name))
            lists.append([(place.name, one) for one in found])
        choices = [dict(choice) for choice in itertools.product(*lists)]
        if len(on_the_way) < 2:
            return choices
        straight = cache(distance_km)  # The pairs share most of their legs.
        return sorted(choices, key=lambda choice: self._straight(trips, choice, straight))[:_PAIRS]

    def _straight(
        self, trips: Sequence[Trip], choice: Choice, distance: Callable[[Point, Point], float]
    ) -> float:
        """The kilometres of a week in straight lines, for all people together."""
        return sum(
            float(trip.times_per_week)
            * len(trip.people)
            * sum(distance(start, end) for start, end in itertools.pairwise(self._stops(trip, choice)))
            for trip in trips
        )

    def candidates(self, place: StopPlace, most: int, trips: Sequence[Trip] | None = None) -> list[Place]:
        """The places on the way with the shortest detours in a straight line."""
        assert place.kind is not None
        used = self._travel.trips if trips is None else trips
        return self._places.on_the_way(place.kind, self._neighbours(place.name, used), most)

    def _neighbours(self, name: str, trips: Sequence[Trip]) -> list[tuple[Point, Point | None, float]]:
        """The stops before and after an automatic place in each trip, and how often people go there.

        A neighbour that is automatic too is not known yet, so the one behind it counts.
        """
        found = []
        for trip in trips:
            for at, stop in enumerate(trip.stops):
                if stop == name:
                    before = [self._points[one] for one in trip.stops[:at] if one in self._points]
                    after = [self._points[one] for one in trip.stops[at + 1 :] if one in self._points]
                    ends = [*before[-1:], *after[:1]] or [self._points[HOME]]
                    often = float(trip.times_per_week) * len(trip.people)
                    found.append((ends[0], ends[1] if len(ends) > 1 else None, often))
        return found

    def missing(self, known: Known) -> set[Question]:
        """The legs that `week` needs now. When we know them, it can need others, so ask again.

        A trip needs a route by car only when the bike is not possible.
        """
        found: set[Question] = set()
        for trips, choices in self._groups:
            for trip, choice in itertools.product(trips, choices):
                try:
                    self._way(trip, self._stops(trip, choice), known)
                except _Missing as missing:
                    found.update(missing.questions)
        return found

    def week(self, known: Known) -> Week:
        """The week with the automatic places that give the lowest weekly time."""
        journeys: dict[str, Journey] = {}
        chosen = dict(self._settled)
        for trips, choices in self._groups:
            options = [([self._journey(trip, choice, known) for trip in trips], choice) for choice in choices]
            best, choice = min(options, key=lambda option: _time(option[0]))
            journeys |= {journey.trip.name: journey for journey in best}
            chosen |= choice
        return Week([journeys[trip.name] for trip in self._travel.trips], chosen)

    def _journey(self, trip: Trip, choice: Choice, known: Known) -> Journey:
        stops = self._stops(trip, choice)
        return Journey(trip, stops, self._way(trip, stops, known))

    def _way(self, trip: Trip, stops: Sequence[Point], known: Known) -> Way | None:
        if trip.mode is TravelMode.TRANSIT:
            return _by_transit(stops, trip.arrive_by, known)
        if trip.mode is not TravelMode.AUTO:
            return self._by(_MODES[trip.mode], stops, known)
        most = self._travel.bike_max_km if trip.bike_max_km is None else trip.bike_max_km
        # One mode for the whole trip, because nobody can take the car from the daycare after a ride there.
        # No road is shorter than the straight line, so a long trip needs no route by bike.
        if sum(distance_km(start, end) for start, end in itertools.pairwise(stops)) <= most:
            bike = self._by(Mode.BIKE, stops, known)
            if bike and bike.km <= most:
                return bike
        return self._by(Mode.CAR, stops, known) or self._by(Mode.BIKE, stops, known)

    def _by(self, mode: Mode, stops: Sequence[Point], known: Known) -> Way | None:
        speed = float(self._travel.bike_speed) if mode is Mode.BIKE else 0.0
        questions = [Question(start, end, mode, speed) for start, end in itertools.pairwise(stops)]
        if unknown := [question for question in questions if question not in known]:
            raise _Missing(unknown)
        legs = [leg for question in questions if (leg := known[question])]
        if len(legs) < len(questions):
            return None
        overhead = float(self._travel.car_overhead_min) if mode is Mode.CAR else 0
        return Way(
            mode,
            sum(leg.minutes + overhead for leg in legs),
            sum(leg.km for leg in legs),
            any(leg.ferry for leg in legs),
        )

    def _stops(self, trip: Trip, choice: Choice) -> list[Point]:
        return [choice[stop].point if stop in choice else self._points[stop] for stop in trip.stops]


def _by_transit(stops: Sequence[Point], arrive_by: time, known: Known) -> Way | None:
    """From the last leg back: each leg must arrive when the next one leaves. The minutes count the waits."""
    legs: list[Leg] = []
    target = arrive_by
    for start, end in reversed(list(itertools.pairwise(stops))):
        question = Question(start, end, Mode.TRANSIT, 0.0, target)
        if question not in known:
            raise _Missing([question])
        leg = known[question]
        if leg is None or leg.leaves is None:
            return None
        legs.append(leg)
        target = leg.leaves
    first, last = legs[-1], legs[0]
    assert first.leaves is not None
    assert last.leaves is not None
    arrives = datetime.combine(_ANY_DAY, last.leaves) + timedelta(minutes=last.minutes)
    minutes = (arrives - datetime.combine(_ANY_DAY, first.leaves)).total_seconds() / 60
    if minutes < 0:  # the trip goes past midnight
        minutes += 24 * 60
    return Way(
        Mode.TRANSIT,
        minutes,
        sum(leg.km for leg in legs),
        any(leg.ferry for leg in legs),
        first.leaves,
        all(leg.walk_only for leg in legs),
    )


def _together(names: Iterable[str], trips: Sequence[Trip]) -> list[tuple[list[str], list[Trip]]]:
    """Trips that share an automatic place on the way, with the names of those places.

    Only these depend on each other, so each group can choose alone.
    """
    names = set(names)
    groups: list[tuple[set[str], list[Trip]]] = []
    for trip in trips:
        own, joined = names & set(trip.stops), [trip]
        for group in [one for one in groups if one[0] & own]:
            groups.remove(group)
            own, joined = own | group[0], [*group[1], *joined]
        groups.append((own, joined))
    return [(sorted(own), joined) for own, joined in groups]


def _time(journeys: Iterable[Journey]) -> float:
    return sum(journey.weekly if journey.way else math.inf for journey in journeys)


def legs_for(planners: Sequence[Planner], known: Known, router: Router) -> dict[Question, Leg | None]:
    """Calculate the legs that these need and that are not known."""
    found: dict[Question, Leg | None] = {}
    everything = ChainMap(found, dict(known))
    # An answer can lead to a new question, such as the car when the way by bike is too long.
    while questions := set().union(*(planner.missing(everything) for planner in planners)):
        by_way: dict[tuple[Mode, float, time | None], list[Question]] = {}
        for question in questions:
            by_way.setdefault((question.mode, question.bike_speed, question.arrive_by), []).append(question)
        for (mode, speed, arrive_by), same in by_way.items():
            legs = router.legs([(one.start, one.end) for one in same], mode, speed or ANY_BIKE, arrive_by)
            found |= zip(same, legs, strict=True)
    return found
