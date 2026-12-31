"""What the page about one home shows of the public registers."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from boligradar.model import (
    Buildings,
    Checked,
    Heritage,
    Home,
    Nature,
    Noise,
    OpenWaters,
    Plans,
    Property,
    SchoolDistricts,
    Soil,
    Valuation,
    WaterThreat,
)
from boligradar.registers.buildings import BuildingRegister
from boligradar.registers.cadastre import CadastreRegister
from boligradar.registers.heritage import HeritageRegister
from boligradar.registers.nature import NatureRegister
from boligradar.registers.noise import NoiseRegister
from boligradar.registers.open_water import OpenWaterRegister
from boligradar.registers.plans import PlanRegister
from boligradar.registers.school_districts import SchoolDistrictRegister
from boligradar.registers.soil import SoilRegister
from boligradar.registers.valuation import ValuationRegister
from boligradar.registers.water import WaterRegister


class HollowView(BaseModel):
    depth: float  # metres
    rain: float  # the millimetres of rain that fill it


class WaterView(BaseModel):
    hollow: HollowView | None
    threats: list[WaterThreat]
    municipality_has_marks: bool


class PartView[T](BaseModel):
    """The answer of one register. `found` is None when the register has nothing about the place."""

    looked_up: datetime
    found: T | None
    credit: str


class SurroundingsView(BaseModel):
    """A part is None when it has not been checked. That never means "no risk"."""

    can_check: bool  # whether we know the place, because the address register found the home
    # Whether the register can say something about this home alone. The page leaves out the other parts.
    has_building: bool
    has_own_property: bool
    property: PartView[Property] | None
    buildings: PartView[Buildings] | None
    plans: PartView[Plans] | None
    heritage: PartView[Heritage] | None
    water: PartView[WaterView] | None
    soil: PartView[Soil] | None
    noise: PartView[Noise] | None
    nature: PartView[Nature] | None  # that the law protects (§ 3), as far as it is registered
    open_water: PartView[OpenWaters] | None  # within 100 m of the plot, without small garden ponds
    valuation: PartView[Valuation] | None
    school_district: PartView[SchoolDistricts] | None  # Its list is empty when the home is in none.

    @classmethod
    def of(cls, home: Home) -> SurroundingsView:
        about = home.surroundings
        water = None
        if about.water:
            found = about.water.found
            water = PartView[WaterView](
                looked_up=about.water.looked_up,
                found=found
                and WaterView(
                    hollow=found.hollow
                    and HollowView(depth=float(found.hollow.depth), rain=float(found.hollow.rain)),
                    threats=list(found.threats),
                    municipality_has_marks=found.municipality_has_marks,
                ),
                credit=WaterRegister.credit,
            )
        return cls(
            can_check=home.site is not None,
            has_building=home.home_type.has_building,
            has_own_property=home.home_type.has_own_property,
            property=_part(about.property, CadastreRegister.credit),
            buildings=_part(about.buildings, BuildingRegister.credit),
            plans=_part(about.plans, PlanRegister.credit),
            heritage=_part(about.heritage, HeritageRegister.credit),
            water=water,
            soil=_part(about.soil, SoilRegister.credit),
            noise=_part(about.noise, NoiseRegister.credit),
            nature=_part(about.nature, NatureRegister.credit),
            open_water=_part(about.open_water, OpenWaterRegister.credit),
            valuation=_part(about.valuation, ValuationRegister.credit),
            school_district=_part(about.school_district, SchoolDistrictRegister.credit),
        )


def _part[T](answer: Checked[T] | None, credit: str) -> PartView[T] | None:
    if answer is None:
        return None
    return PartView(looked_up=answer.looked_up, found=answer.found, credit=credit)
