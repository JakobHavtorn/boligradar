"""Invented answers of the building register."""

from decimal import Decimal

from boligradar.model import Building, BuildingKind, Buildings, Unit


def building(kind=BuildingKind.HOME, **known):
    unknown = dict.fromkeys(Building.model_fields) | {"can_have_asbestos_roof": False}
    return Building(**{**unknown, "kind": kind, **known})


def buildings(*others, basement=0, unit=None, **main):
    dwelling = dict.fromkeys(Unit.model_fields) | (unit or {})
    return Buildings(
        unit=Unit(**dwelling),
        main=building(**main),
        basement=Decimal(basement),
        basement_to_live_in=Decimal(0),
        used_attic=Decimal(0),
        others=others,
    )
