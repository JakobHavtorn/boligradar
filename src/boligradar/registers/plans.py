"""The local plans at a home, and the proposals near it, from Plandata."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from typing import Any

from boligradar.model import LocalPlan, PlanRules, Plans, Site
from boligradar.registers.base import UNEXPECTED_FORM, Answer, Found, Unavailable
from boligradar.registers.map_service import Layer, MapService

PLANDATA = "https://geoserver.plandata.dk/geoserver/wfs"

_COLUMNS = ("planid", "plannr", "plannavn", "anvendelsegenerel", "doklink")
_NUMBERS = ("bebygpct", "maxetager", "maxbygnhjd", "zonestatus")
# A plan can have numbers for one use, such as "terraced houses". These are the first of up to ten uses.
_BY_USE = tuple(f"{name}{at}" for name in ("bygpct", "maxetage", "maxbhjd") for at in (1, 2, 3))
_RULES = (*_NUMBERS, *_BY_USE)
_ADOPTED = Layer("pdk:theme_pdk_lokalplan_vedtaget", "geometri", (*_COLUMNS, "datoikraft", *_RULES))
_PARTS = Layer("pdk:theme_pdk_lokalplandelomraade_vedtaget", "geometri", ("lokplan_id", "delnr", *_RULES))
_PROPOSED = Layer("pdk:theme_pdk_lokalplan_forslag", "geometri", (*_COLUMNS, "datostart", "datoslut"))


class PlanRegister:
    name = "Plandata.dk"
    credit = "Planer: Plandata.dk, Plan- og Landdistriktsstyrelsen, CC BY 4.0"

    def __init__(self, near: int, service: MapService | None = None) -> None:
        """`near` is the distance in metres within which a proposal counts as nearby."""
        self._near = near
        self._service = service or MapService(self.name, PLANDATA)

    def lookup(self, questions: Sequence[Site]) -> list[Answer[Plans]]:
        return [self._find(site) for site in questions]

    def _find(self, site: Site) -> Answer[Plans]:
        adopted = self._service.around(_ADOPTED, site.point)
        if isinstance(adopted, Unavailable):
            return adopted
        proposed = self._service.around(_PROPOSED, site.point)
        if isinstance(proposed, Unavailable):
            return proposed
        rules = self._rules(site, adopted)
        if isinstance(rules, Unavailable):
            return rules
        near = self._service.around(_PROPOSED, site.point, self._near)
        if isinstance(near, Unavailable):
            return near
        try:
            here = {one["planid"] for one in proposed}
            return Found(
                Plans(
                    adopted=tuple(
                        _plan(one, since="datoikraft").model_copy(update={"rules": rules[one["planid"]]})
                        for one in adopted
                    ),
                    proposed=tuple(_proposal(one) for one in proposed),
                    nearby=tuple(_proposal(one) for one in near if one["planid"] not in here),
                    near=self._near,
                )
            )
        except UNEXPECTED_FORM:
            return self._service.unreadable

    def _rules(self, site: Site, plans: list[dict[str, Any]]) -> dict[int, PlanRules] | Unavailable:
        """The numbers of each plan, or of its part with the home."""
        if not plans:
            return {}
        parts = self._service.around(_PARTS, site.point)
        if isinstance(parts, Unavailable):
            return parts
        rules = {}
        try:
            for plan in plans:
                own = [part for part in parts if part["lokplan_id"] == plan["planid"]]
                has_parts = bool(own) or self._service.has_any(_PARTS, "lokplan_id", plan["planid"])
                if isinstance(has_parts, Unavailable):
                    return has_parts
                rules[plan["planid"]] = _rules_of(plan, own, has_parts=has_parts)
        except UNEXPECTED_FORM:
            return self._service.unreadable
        return rules


def _rules_of(plan: dict[str, Any], parts: list[dict[str, Any]], *, has_parts: bool) -> PlanRules:
    """A number that the part leaves empty is that of the whole plan."""
    part = parts[0] if len(parts) == 1 else {}
    share, floors, height, zone = (plan[name] if part.get(name) is None else part[name] for name in _NUMBERS)
    return PlanRules(
        share=share,
        floors=floors,
        height=height,
        zone=zone,
        part=part.get("delnr"),
        is_part_unknown=has_parts and not part,
        differs_by_use=any(entry[name] is not None for entry in (plan, *parts) for name in _BY_USE),
    )


def _proposal(entry: dict[str, Any]) -> LocalPlan:
    return _plan(entry, since="datostart", until="datoslut")


def _plan(entry: dict[str, Any], since: str, until: str | None = None) -> LocalPlan:
    link = entry["doklink"]
    return LocalPlan(
        number=str(entry["plannr"]),
        name=entry["plannavn"].strip(),
        use=entry["anvendelsegenerel"],
        since=_day(entry[since]),
        until=_day(entry[until]) if until else None,
        # The page makes a link of it, so it must be the address of a web page.
        url=link if link and link.startswith("https://") else None,
    )


def _day(number: int | None) -> date | None:
    """Plandata writes a day as the number 20261228."""
    return datetime.strptime(str(number), "%Y%m%d").date() if number else None
