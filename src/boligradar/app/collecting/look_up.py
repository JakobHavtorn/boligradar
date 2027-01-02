"""Asks the public registers what the stored searches and homes need."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from typing import NamedTuple

from boligradar.app.storage.address_store import Addresses, look_up_addresses
from boligradar.app.storage.border_store import Borders, look_up_borders
from boligradar.app.storage.database import Database
from boligradar.app.storage.settings import Settings
from boligradar.app.storage.site_store import SiteCheck
from boligradar.model import HomeType, Sentence
from boligradar.registers.buildings import BuildingRegister
from boligradar.registers.cadastre import CadastreRegister
from boligradar.registers.datafordeler import Datafordeler
from boligradar.registers.heritage import HeritageRegister
from boligradar.registers.nature import NatureRegister
from boligradar.registers.noise import NoiseRegister
from boligradar.registers.open_water import OpenWaterRegister
from boligradar.registers.plans import PlanRegister
from boligradar.registers.price_index import PriceIndexRegister
from boligradar.registers.school_districts import SchoolDistrictRegister
from boligradar.registers.soil import SoilRegister
from boligradar.registers.valuation import ValuationRegister
from boligradar.registers.water import WaterRegister

# A new proposal has a hearing of a few weeks, so it must not come late. The other maps change slowly.
_PLANS_GOOD_FOR = timedelta(days=7)
_MAPS_GOOD_FOR = timedelta(days=30)
_FACTS_GOOD_FOR = timedelta(days=30)


WITH_BUILDING = frozenset(one for one in HomeType if one.has_building)
WITH_OWN_PROPERTY = frozenset(one for one in HomeType if one.has_own_property)
WITH_PRICE_INDEX = WITH_BUILDING & WITH_OWN_PROPERTY


class Registers(NamedTuple):
    addresses: Addresses
    borders: Borders
    sites: Sequence[SiteCheck] = ()  # what to ask about the place of each home


def site_checks(settings: Settings, service: Datafordeler) -> list[SiteCheck]:
    return [
        SiteCheck("property", CadastreRegister(service), _FACTS_GOOD_FOR, WITH_OWN_PROPERTY),
        SiteCheck("buildings", BuildingRegister(service), _FACTS_GOOD_FOR, WITH_BUILDING),
        SiteCheck("plans", PlanRegister(settings.surroundings.proposals_within), _PLANS_GOOD_FOR),
        SiteCheck("heritage", HeritageRegister(), _MAPS_GOOD_FOR),
        SiteCheck("water", WaterRegister(), _MAPS_GOOD_FOR),
        SiteCheck("soil", SoilRegister(service), _FACTS_GOOD_FOR),
        SiteCheck("nature", NatureRegister(service), _MAPS_GOOD_FOR),
        SiteCheck("open_water", OpenWaterRegister(service), _MAPS_GOOD_FOR),
        SiteCheck("noise", NoiseRegister(), _FACTS_GOOD_FOR),
        SiteCheck("valuation", ValuationRegister(service), _FACTS_GOOD_FOR, WITH_OWN_PROPERTY),
        SiteCheck("price_index", PriceIndexRegister(), _FACTS_GOOD_FOR, WITH_PRICE_INDEX),
        SiteCheck("school_district", SchoolDistrictRegister(), _MAPS_GOOD_FOR),
    ]


def look_up_all(registers: Registers, database: Database, clock: Callable[[], datetime]) -> Sentence | None:
    """Look up every address and border without an answer. Returns why some have to wait for the next time."""
    border_problem = look_up_borders(registers.borders, database, clock)
    return look_up_addresses(registers.addresses, database, clock) or border_problem
