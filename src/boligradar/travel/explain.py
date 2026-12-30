"""Says how the weekly travel time of one home comes about, and what else the user can choose."""

from __future__ import annotations

import itertools
from typing import NamedTuple

from boligradar.model import Point, StopPlace, Travel, TravelMode
from boligradar.travel.faults import left_out
from boligradar.travel.nearest import Nearest
from boligradar.travel.places import Place, Places
from boligradar.travel.router import ANY_BIKE, Mode, Router
from boligradar.travel.trips import Choice, Journey, Known, Planner, Way, Week, legs_for

_OTHERS = 2  # that the user can choose instead
_LOOKED_AT = 8  # places in a straight line that can be among the best


class Option(NamedTuple):
    """A place that the user can choose instead of the one that counts."""

    place: Place
    difference: float | None  # What it adds to the week, in minutes. None when a trip has no route to it.


class ExplainedTrip(NamedTuple):
    journey: Journey
    other: Way | None  # With the other mode, when Boligradar chose between the bike and the car.


class Explained(NamedTuple):
    trips: list[ExplainedTrip]
    chosen: Choice  # the automatic places, by name
    options: dict[str, list[Option]]


class Explainer:
    """Calculates on the spot, because the user looks at only one home."""

    def __init__(
        self,
        travel: Travel,
        home: Point,
        near: Nearest,
        places: Places,
        router: Router,
        known: Known,
        *,
        timetables: bool = False,
    ) -> None:
        self._timetables = timetables
        self._travel = travel
        self._home = home
        self._near = near
        self._places = places
        self._router = router
        self._known = dict(known)

    def explain(self, choice: Choice) -> Explained:
        """`choice` has what the user chose. Raises `CannotPlan`.

        A fault in another mode or in an option leaves out only that part.
        """
        week = self._week(self._travel, choice)
        return Explained(
            [ExplainedTrip(journey, self._other_way(journey, week.chosen)) for journey in week.journeys],
            week.chosen,
            {
                place.name: self._options(place, week, choice)
                for place in self._travel.places
                if place.name in week.chosen
            },
        )

    def _planner(self, travel: Travel, choice: Choice) -> Planner:
        return Planner(travel, self._home, self._near, self._places, choice, timetables=self._timetables)

    def _week(self, travel: Travel, choice: Choice) -> Week:
        planner = self._planner(travel, choice)
        self._known |= legs_for([planner], self._known, self._router)
        return planner.week(self._known)

    def _other_way(self, journey: Journey, chosen: Choice) -> Way | None:
        if journey.trip.mode is not TravelMode.AUTO or journey.way is None:
            return None
        mode = TravelMode.CAR if journey.way.mode is Mode.BIKE else TravelMode.BIKE
        trip = journey.trip.model_copy(update={"mode": mode})
        with left_out("the other mode of a trip"):
            return self._week(self._travel.model_copy(update={"trips": (trip,)}), chosen).journeys[0].way
        return None

    def _options(self, place: StopPlace, week: Week, choice: Choice) -> list[Option]:
        others = {name: one for name, one in choice.items() if name != place.name}
        candidates: list[Place] = []
        with left_out("the other places for a trip"):
            if place.on_the_way:
                candidates = self._planner(self._travel, others).candidates(place, _LOOKED_AT)
            else:
                candidates = self._closest(place)[: _OTHERS + 1]
        options = []
        for one in candidates:
            if one != week.chosen[place.name]:
                with left_out("another place for a trip"):
                    options.append(Option(one, self._difference(week, {**others, place.name: one})))
        if place.on_the_way:
            options.sort(key=lambda option: (option.difference is None, option.difference or 0))
        return options[:_OTHERS]

    def _closest(self, place: StopPlace) -> list[Place]:
        """By the way on foot."""
        assert place.kind is not None
        near = [
            one for _, one in itertools.islice(self._places.by_distance(place.kind, self._home), _LOOKED_AT)
        ]
        legs = self._router.legs([(self._home, one.point) for one in near], Mode.WALK, ANY_BIKE)
        reached = [(leg.km, one) for leg, one in zip(legs, near, strict=True) if leg]
        return [one for _, one in sorted(reached, key=lambda found: found[0])]

    def _difference(self, week: Week, choice: Choice) -> float | None:
        other = self._week(self._travel, choice).minutes
        return None if other is None or week.minutes is None else other - week.minutes
