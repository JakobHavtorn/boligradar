"""The weekly travel time of a household from one home, over its trips."""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterable, Iterator, Mapping, Sequence
from typing import NamedTuple

from boligradar.model import HOME, Point, StopPlace, Travel, TravelMode, Trip
from boligradar.travel.distance import distance_km
from boligradar.travel.nearest import Nearest
from boligradar.travel.places import Place, Places
from boligradar.travel.router import Leg, Mode

ALONE = 20  # The places that we compare for one that is on the way.
TOGETHER = 8  # For each of two that depend on each other, because every pair counts.
_MODES = {TravelMode.BIKE: Mode.BIKE, TravelMode.CAR: Mode.CAR, TravelMode.WALK: Mode.WALK}


class Question(NamedTuple):
    """A leg that the route planner must calculate."""

    start: Point
    end: Point
    mode: Mode
    bike_speed: float  # 0 when the leg is not by bike, so that another speed needs no new route


class Way(NamedTuple):
    """A whole trip with one mode."""

    mode: Mode
    minutes: float  # one time, with the minutes to park and walk
    km: float
    ferry: bool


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
    def problem(self) -> str | None:
        """Why the time is unknown."""
        lost = [journey.trip.name for journey in self.journeys if journey.way is None]
        return f"there is no route for {lost[0]}" if lost else None

    @property
    def minutes(self) -> float | None:
        return None if self.problem else sum(journey.weekly for journey in self.journeys)

    @property
    def longest(self) -> float | None:
        """The minutes of the longest trip, one time."""
        return None if self.problem else max(one.way.minutes for one in self.journeys if one.way)


class NoPlace(Exception):
    """There is no place of a kind that the trips need. The message is for the user."""


class _Missing(Exception):
    def __init__(self, questions: Sequence[Question]) -> None:
        super().__init__()
        self.questions = questions


type Known = Mapping[Question, Leg | None]
type _Choice = dict[str, Place]


class Planner:
    """Plans the trips from one home. It needs the nearest places, and then the legs that are `missing`."""

    def __init__(self, travel: Travel, home: Point, near: Nearest, places: Places) -> None:
        self._travel = travel
        self._points = {HOME: home}
        self._closest: _Choice = {}
        used = {stop for trip in travel.trips for stop in trip.stops}
        on_the_way = []
        for place in travel.places:
            if place.name not in used:
                continue
            if place.point:
                self._points[place.name] = place.point
            elif place.on_the_way:
                on_the_way.append(place)
            elif place.kind:
                found = near[place.kind]
                if found is None or found.point is None:
                    raise NoPlace(f"we found no way to {place.name}")
                self._closest[place.name] = Place(place.kind, found.name, found.point)
                self._points[place.name] = found.point
        self._groups = [
            (trips, list(self._choices(names, trips, on_the_way, places)))
            for names, trips in _together([place.name for place in on_the_way], travel.trips)
        ]

    def _choices(
        self, names: Sequence[str], trips: Sequence[Trip], on_the_way: Sequence[StopPlace], places: Places
    ) -> Iterator[_Choice]:
        """Every combination of the automatic places in `names` that is worth a calculation."""
        most = ALONE if len(names) == 1 else TOGETHER
        lists = []
        for place in on_the_way:
            if place.name in names:
                assert place.kind is not None
                found = places.on_the_way(place.kind, self._neighbours(place.name, trips), most)
                if not found:
                    raise NoPlace(f"we found no way to {place.name}")
                lists.append([(place.name, one) for one in found])
        return (dict(choice) for choice in itertools.product(*lists))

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
        chosen = dict(self._closest)
        for trips, choices in self._groups:
            options = [([self._journey(trip, choice, known) for trip in trips], choice) for choice in choices]
            best, choice = min(options, key=lambda option: _time(option[0]))
            journeys |= {journey.trip.name: journey for journey in best}
            chosen |= choice
        return Week([journeys[trip.name] for trip in self._travel.trips], chosen)

    def _journey(self, trip: Trip, choice: _Choice, known: Known) -> Journey:
        stops = self._stops(trip, choice)
        return Journey(trip, stops, self._way(trip, stops, known))

    def _way(self, trip: Trip, stops: Sequence[Point], known: Known) -> Way | None:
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

    def _stops(self, trip: Trip, choice: _Choice) -> list[Point]:
        return [choice[stop].point if stop in choice else self._points[stop] for stop in trip.stops]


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
