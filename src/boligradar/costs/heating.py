"""Estimates what heating and hot water cost in a home.

The energy label says what a building uses with normal use. Measured use is different: homes with a good label
use more than the label says, and homes with a poor label use much less. So the rates here are measured use.
"""

from __future__ import annotations

from decimal import Decimal
from typing import NamedTuple

from boligradar.costs.maintenance import Line
from boligradar.model import (
    Frozen,
    Heating,
    Home,
    HomeType,
    TextKey,
    danish,
    sentence,
    unkeyed,
)


class HeatUse(Frozen):
    """What a house uses for heating and hot water, in kWh of heat per m² per year."""

    label_a2020: Decimal = Decimal(47)
    label_a2015: Decimal = Decimal(49)
    label_a2010: Decimal = Decimal(50)
    label_a: Decimal = Decimal(68)
    label_b: Decimal = Decimal(74)
    label_c: Decimal = Decimal(95)
    label_d: Decimal = Decimal(109)
    label_e: Decimal = Decimal(117)
    label_f: Decimal = Decimal(121)
    label_g: Decimal = Decimal(125)
    built_until_1960: Decimal = Decimal(130)
    built_until_1980: Decimal = Decimal(115)
    built_until_2000: Decimal = Decimal(97)
    built_later: Decimal = Decimal(83)
    typical: Decimal = Decimal(107)
    apartment_share: Decimal = Decimal("0.91")  # what an apartment uses, as a part of what a house uses

    def for_label(self, label: str) -> Decimal | None:
        use: Decimal | None = getattr(self, f"label_{label.lower()}", None)
        return use

    def for_build_year(self, year: int) -> Decimal:
        if year <= 1960:
            return self.built_until_1960
        if year <= 1980:
            return self.built_until_1980
        return self.built_until_2000 if year <= 2000 else self.built_later


class HeatPrice(Frozen):
    """What one kind of heating costs."""

    per_kwh: Decimal  # kr. per kWh of heat in the home, so it counts what the boiler loses
    yearly: Decimal  # the fixed fee or the service, in kr. per year
    yearly_in_apartment: Decimal | None = None  # None means the same as in a house


class HeatingRates(Frozen):
    """The settings file explains the defaults."""

    use: HeatUse = HeatUse()
    district: HeatPrice = HeatPrice(
        per_kwh=Decimal("0.69"), yearly=Decimal(4525), yearly_in_apartment=Decimal(3336)
    )
    heat_pump: HeatPrice = HeatPrice(per_kwh=Decimal("0.59"), yearly=Decimal(1995))
    gas: HeatPrice = HeatPrice(per_kwh=Decimal("1.13"), yearly=Decimal(2250))
    oil: HeatPrice = HeatPrice(per_kwh=Decimal("1.97"), yearly=Decimal(2705))
    electric: HeatPrice = HeatPrice(per_kwh=Decimal("1.96"), yearly=Decimal(0))
    solid: HeatPrice = HeatPrice(per_kwh=Decimal("0.98"), yearly=Decimal(1950))

    def price_of(self, heating: Heating) -> HeatPrice | None:
        """None for a kind that is not one of the usual ones."""
        return {
            Heating.DISTRICT: self.district,
            Heating.HEAT_PUMP: self.heat_pump,
            Heating.GAS: self.gas,
            Heating.OIL: self.oil,
            Heating.ELECTRIC: self.electric,
            Heating.SOLID: self.solid,
        }.get(heating)


NO_HEATING_ESTIMATE = sentence(TextKey.REASON_HEATING_USE)


class HeatingCost(NamedTuple):
    """An estimate, never a known amount."""

    lines: list[Line]
    missing: list[str]  # the search fields that we did not know
    yearly: Decimal | None  # None when we know too little to estimate. It is never zero for that reason.

    @property
    def monthly(self) -> Decimal | None:
        return None if self.yearly is None else self.yearly / 12


def estimate_heating(home: Home, rates: HeatingRates) -> HeatingCost:
    """Nothing for a holiday home, because it depends on how much the household uses it, or for a plot."""
    if home.home_type in (HomeType.HOLIDAY_HOME, HomeType.PLOT):
        return HeatingCost([], [], None)
    buildings = home.surroundings.buildings
    heating = buildings.found.main.heating if buildings and buildings.found else None
    area = home.fields.living_area
    needed = {"living_area": area, "heating": heating}
    missing = [name for name, value in needed.items() if value is None]
    price = None if heating is None else rates.price_of(heating)
    if area is None or heating is None or price is None:
        return HeatingCost([], missing, None)
    use, reason, values, unknown = _use(home, rates.use)
    is_apartment = home.home_type.is_shared
    fee = (
        price.yearly_in_apartment if is_apartment and price.yearly_in_apartment is not None else price.yearly
    )
    lines = [
        Line(
            unkeyed(str(heating)),
            use * area * price.per_kwh,
            sentence(reason, *values, danish(area), danish(price.per_kwh)),
        )
    ]
    if fee:
        is_district = heating is Heating.DISTRICT
        lines.append(
            Line(
                sentence(TextKey.LINE_FIXED_FEE),
                fee,
                sentence(TextKey.LINE_FIXED_FEE_REASON),
            )
            if is_district
            else Line(sentence(TextKey.LINE_SERVICE), fee, sentence(TextKey.LINE_SERVICE_REASON))
        )
    return HeatingCost(lines, unknown, sum((line.yearly for line in lines), Decimal(0)))


def _use(home: Home, use: HeatUse) -> tuple[Decimal, TextKey, tuple[str, ...], list[str]]:
    """The use per m², the key of where it comes from, its values, and the fields that would make it
    better."""
    label, year = home.fields.energy_label, home.fields.build_year
    share = use.apartment_share if home.home_type.is_shared else Decimal(1)
    if label is not None and (measured := use.for_label(label)) is not None:
        return (
            measured * share,
            TextKey.LINE_HEATING_LABEL,
            (
                danish(round(measured * share)),
                str(label),
            ),
            [],
        )
    if year is not None:
        return (
            use.for_build_year(year) * share,
            TextKey.LINE_HEATING_YEAR,
            (
                danish(round(use.for_build_year(year) * share)),
                str(year),
            ),
            ["energy_label"],
        )
    return (
        use.typical * share,
        TextKey.LINE_HEATING_TYPICAL,
        (danish(round(use.typical * share)),),
        [
            "energy_label",
            "build_year",
        ],
    )
