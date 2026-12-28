"""Estimates what it costs to keep a home in repair.

The model is a list of components. To add a variable, write a new component and add it to `COMPONENTS`.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from decimal import Decimal
from typing import NamedTuple

from boligradar.model import Frozen, Home, HomeType


class MaintenanceRates(Frozen):
    """Amounts in kr. per m² of living area per year. The settings file explains the defaults."""

    house_per_m2: Decimal = Decimal(90)
    terraced_house_per_m2: Decimal = Decimal(70)
    apartment_per_m2: Decimal = Decimal("59.25")  # the inside only, because the association pays for the rest
    new_for_years: int = 10
    per_year_of_age: Decimal = Decimal(1)
    most_for_age: Decimal = Decimal(80)
    assumed_age: int = 50  # used when the build year is unknown, so that such a home does not look cheap


class Line(NamedTuple):
    label: str
    yearly: Decimal
    reason: str
    missing: str | None = (
        None  # the listing field that we did not know, when the amount rests on an assumption
    )


class Missing(NamedTuple):
    """The component cannot give an amount without this listing field."""

    field: str


type Component = Callable[[Home, MaintenanceRates, int], Line | Missing | None]
"""Takes a home, the rates and the current year. None means that the component does not apply."""


class Maintenance(NamedTuple):
    """An estimate, never a known amount."""

    lines: list[Line]
    missing: list[str]
    yearly: Decimal | None  # None when we know too little to estimate. It is never zero for that reason.

    @property
    def monthly(self) -> Decimal | None:
        return None if self.yearly is None else self.yearly / 12


def danish(number: Decimal) -> str:
    """A number as Danes write it, such as 1.200,5, for the reason of a line."""
    return f"{number:,}".translate(str.maketrans(",.", ".,"))


def base_rate(home: Home, rates: MaintenanceRates, year: int) -> Line | Missing:
    area = home.fields.living_area
    if area is None:
        return Missing("living_area")
    rate, kind = {
        HomeType.HOUSE: (rates.house_per_m2, "a house"),
        HomeType.TERRACED_HOUSE: (rates.terraced_house_per_m2, "a terraced house"),
        HomeType.APARTMENT: (rates.apartment_per_m2, "the inside of an apartment"),
        HomeType.HOLIDAY_HOME: (rates.house_per_m2, "a house"),
        HomeType.COOPERATIVE_HOME: (rates.apartment_per_m2, "the inside of a cooperative home"),
    }[home.home_type]
    return Line("Upkeep", rate * area, f"{danish(rate)} kr. per m² for {kind} of {danish(area)} m²")


def age(home: Home, rates: MaintenanceRates, year: int) -> Line | Missing | None:
    """One owner of a shared building does not pay for its age alone, so it adds nothing there."""
    if home.home_type.is_shared:
        return None
    area, built = home.fields.living_area, home.fields.build_year
    if area is None:
        return Missing("living_area")
    years = rates.assumed_age if built is None else max(0, year - built)
    rate = min(rates.most_for_age, max(0, years - rates.new_for_years) * rates.per_year_of_age)
    if rate == 0:
        return None
    if built is None:
        reason = f"{rate} kr. per m². The build year is unknown, so we assume {years} years"
        return Line("Age", rate * area, reason, missing="build_year")
    return Line("Age", rate * area, f"{rate} kr. per m² for a home from {built}")


COMPONENTS: tuple[Component, ...] = (base_rate, age)


def estimate_maintenance(
    home: Home, rates: MaintenanceRates, year: int, components: Sequence[Component] = COMPONENTS
) -> Maintenance:
    """Nothing for a plot, because there is nothing to maintain."""
    if not home.home_type.has_building:
        return Maintenance([], [], None)
    results = [result for component in components if (result := component(home, rates, year)) is not None]
    lines = [result for result in results if isinstance(result, Line)]
    gaps = [result.field for result in results if isinstance(result, Missing)]
    missing = list(dict.fromkeys(gaps + [line.missing for line in lines if line.missing]))
    # A sum without one of its components would look complete, so there is none.
    yearly = None if gaps or not lines else sum((line.yearly for line in lines), Decimal(0))
    return Maintenance(lines, missing, yearly)
