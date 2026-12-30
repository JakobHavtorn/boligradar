"""What the page of a home shows about its trips."""

from __future__ import annotations

from datetime import time
from enum import StrEnum

from pydantic import BaseModel

from boligradar.model import PlaceKind, Point, Travel, TravelMode
from boligradar.travel.explain import Explained, ExplainedTrip, Option
from boligradar.travel.router import Mode
from boligradar.travel.trips import Choice, Way


class WayView(BaseModel):
    mode: Mode
    minutes: float  # with the minutes to park, or to wait for the next line
    km: float
    ferry: bool
    leaves: time | None  # by public transport: the last time to leave
    walk_only: bool  # by public transport: no line is faster than the walk

    @classmethod
    def of(cls, way: Way | None) -> WayView | None:
        if way is None:
            return None
        return cls(
            mode=way.mode,
            minutes=round(way.minutes, 1),
            km=round(way.km, 2),
            ferry=way.ferry,
            leaves=way.leaves,
            walk_only=way.walk_only,
        )


class TripView(BaseModel):
    name: str
    people: list[str]
    stops: list[str]  # names of places in the search, and "home"
    times_per_week: float
    chosen_mode: TravelMode  # what the search says, such as "auto"
    arrive_by: time  # by public transport
    way: WayView | None  # None when there is no route
    other: WayView | None  # with the other mode, when Boligradar chose
    weekly: float  # what it adds to the week, in minutes for all people

    @classmethod
    def of(cls, explained: ExplainedTrip) -> TripView:
        journey = explained.journey
        trip = journey.trip
        return cls(
            name=trip.name,
            people=list(trip.people),
            stops=list(trip.stops),
            times_per_week=float(trip.times_per_week),
            chosen_mode=trip.mode,
            arrive_by=trip.arrive_by,
            way=WayView.of(journey.way),
            other=WayView.of(explained.other),
            weekly=round(journey.weekly, 1),
        )


class Reason(StrEnum):
    """Why a place was chosen."""

    CLOSEST = "closest"
    ON_THE_WAY = "on_the_way"
    BY_USER = "by_user"
    IN_DISTRICT = "in_district"


class OptionView(BaseModel):
    name: str  # empty when the map has none
    point: Point
    difference: float | None  # minutes a week more than now. None when there is no route.

    @classmethod
    def of(cls, option: Option) -> OptionView:
        difference = None if option.difference is None else round(option.difference, 1)
        return cls(name=option.place.name, point=option.place.point, difference=difference)


class ChosenView(BaseModel):
    """The real place behind an automatic one."""

    place: str  # its name in the search
    kind: PlaceKind
    name: str  # empty when the map has none
    point: Point
    reason: Reason
    options: list[OptionView]  # the next best ones


class SpotView(BaseModel):
    """A place on the map."""

    name: str
    point: Point


class TravelView(BaseModel):
    trips: list[TripView]
    chosen: list[ChosenView]
    spots: list[SpotView]  # every place that a trip uses

    @classmethod
    def of(cls, travel: Travel, explained: Explained, choice: Choice) -> TravelView:
        used = {stop for trip in travel.trips for stop in trip.stops}
        chosen, spots = [], []
        for place in travel.places:
            if place.name not in used:
                continue
            found = explained.chosen.get(place.name)
            if found is None:
                assert place.point is not None
                spots.append(SpotView(name=place.name, point=place.point))
                continue
            reason = Reason.ON_THE_WAY if place.on_the_way else Reason.CLOSEST
            if place.in_district:
                reason = Reason.IN_DISTRICT
            if choice.get(place.name) == found:
                reason = Reason.BY_USER
            options = [OptionView.of(option) for option in explained.options[place.name]]
            chosen.append(
                ChosenView(
                    place=place.name,
                    kind=found.kind,
                    name=found.name,
                    point=found.point,
                    reason=reason,
                    options=options,
                )
            )
            spots.append(SpotView(name=found.name or place.name, point=found.point))
        return cls(trips=[TripView.of(trip) for trip in explained.trips], chosen=chosen, spots=spots)


class RouteView(BaseModel):
    """One leg on the map."""

    mode: Mode
    points: list[Point]
