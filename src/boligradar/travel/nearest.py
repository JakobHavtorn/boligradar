"""Finds the nearest place of each kind, by the way that people walk to it."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from boligradar.model import VISITED, PlaceKind, Point
from boligradar.travel.places import NearPlace, Place, Places
from boligradar.travel.router import ANY_BIKE, Mode, Router

MOST_TRIES = 40  # places for each kind. It ends the search of a home on an island without a road.

# None when we found no way to any of them. A kind that people do not go to is left out when the map has none.
type Nearest = dict[PlaceKind, NearPlace | None]


@dataclass
class _Hunt:
    """The search of one home for one kind of place."""

    home: int
    kind: PlaceKind
    start: Point
    waiting: Iterator[tuple[float, Place]]
    best: NearPlace | None = None
    best_by_ferry: NearPlace | None = None  # It counts only when no place has a way on land.
    tries: int = 0

    def next(self) -> Place | None:
        """The next place that can still be nearer than the best one."""
        if self.tries == MOST_TRIES:
            return None
        self.tries += 1
        straight, place = next(self.waiting, (0.0, None))
        # No way is shorter than the straight line, and the next places are farther still.
        return None if self.best and straight >= self.best.km else place

    def add(self, place: NearPlace) -> None:
        if place.ferry:
            self.best_by_ferry = min(filter(None, (self.best_by_ferry, place)), key=lambda one: one.km)
        else:
            self.best = min(filter(None, (self.best, place)), key=lambda one: one.km)


def nearest(starts: Sequence[Point], places: Places, router: Router) -> list[Nearest]:
    """The nearest place of each kind for each start."""
    answers: list[Nearest] = [
        dict.fromkeys(VISITED)
        | {kind: edge for kind in PlaceKind if kind not in VISITED and (edge := places.edge(kind, start))}
        for start in starts
    ]
    hunts = [
        _Hunt(number, kind, start, places.by_distance(kind, start))
        for number, start in enumerate(starts)
        for kind in VISITED
    ]
    # One place for each hunt at a time, so that the route planner always has many questions.
    while round_ := [(hunt, place) for hunt in hunts if (place := hunt.next())]:
        legs = router.legs([(hunt.start, place.point) for hunt, place in round_], Mode.WALK, ANY_BIKE)
        for (hunt, place), leg in zip(round_, legs, strict=True):
            if leg:
                hunt.add(NearPlace(place.name, leg.km, leg.minutes, place.point, leg.ferry))
        hunts = [hunt for hunt, _ in round_]
        for hunt in hunts:
            answers[hunt.home][hunt.kind] = hunt.best or hunt.best_by_ferry
    return answers
