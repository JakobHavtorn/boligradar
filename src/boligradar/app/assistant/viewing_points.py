"""Finds what matters at a viewing: what the search asks for, what is unknown, and where sources disagree."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from decimal import Decimal

from boligradar.app.assistant.home_tools import named_texts, reason_in_english
from boligradar.app.home_page.house_view import HouseView, StatedView
from boligradar.app.home_page.views import PlainValue
from boligradar.extraction.briefing import Brief, Point, Side
from boligradar.model import FIRST_STEP, Building, Home, Surroundings, WaterThreat, in_english, plain_number
from boligradar.search.fields import Field
from boligradar.search.search import Op, Search, Wish

_GOOD, _BAD = 0.6, 0.4  # the share of the points of a wish from which it speaks for or against the home
_OPERATORS = {Op.EQUAL: "", Op.AT_MOST: "at most", Op.AT_LEAST: "at least", Op.IN: "", Op.NOT_IN: "not"}
_NEAR = 0.02  # Two sources that differ by less than 2% agree.


def brief_for(view: HouseView, home: Home, search: Search, fields: Mapping[str, Field]) -> Brief:
    points = list(_points(view, search, fields))
    return Brief(
        points={f"p{number}": point for number, point in enumerate(points, start=1)},
        facts={f"r{number}": fact for number, fact in enumerate(register_facts(home.surroundings), start=1)},
        texts=named_texts(home),
    )


def _points(view: HouseView, search: Search, fields: Mapping[str, Field]) -> Iterator[Point]:
    broken = {one.field for one in view.failures}
    wishes = {one.field: one for one in search.wishes}
    for flag in view.red_flags:
        yield Point(
            "warning",
            f"{in_english(flag.label)}: {' '.join(in_english(one) for one in flag.reason)}",
            Side.AGAINST,
        )
    for limit in search.must:
        if (value := view.values[limit.field]) is not None and limit.value not in (None, ()):
            side = Side.AGAINST if limit.field in broken else Side.FOR
            field = fields[limit.field]
            wanted = f"{_OPERATORS[limit.op]} {_wanted(field, limit.value)}".strip()
            yield Point("limit", f"{_said(field, value)}, and the limit is {wanted}", side)
    for group in view.score_groups:
        for part in group.parts:
            value = view.values[part.field]
            if part.points is None or value is None or not part.most:
                continue
            share = part.points / part.most
            side = Side.FOR if share >= _GOOD else Side.AGAINST if share <= _BAD else Side.EITHER
            field = fields[part.field]
            wish = _wish(field, wishes[part.field])
            text = f"{_said(field, value)}, and the wish is {wish}. It is met for {share:.0%}"
            yield Point("wish", text, side)
    for key, stated in view.stated.items():
        if len(names := _differing(key, stated)) > 1:
            yield Point("disagreement", f"{in_english(fields[key].label)}: {'; '.join(names)}")
    asked = dict.fromkeys([one.field for one in search.must] + [one.field for one in search.wishes])
    for key in asked:
        if view.values[key] is None and key not in view.not_applicable:
            why = reason_in_english(view.reasons[key], fields, view.reasons)
            yield Point("unknown", f"{in_english(fields[key].label)} is unknown: {why}")


def _wanted(field: Field, value: object) -> str:
    if isinstance(value, tuple):
        return " or ".join(str(one) for one in value)
    return _with_unit(field, plain_number(value) if isinstance(value, Decimal) else bool(value))


def _wish(field: Field, wish: Wish) -> str:
    if wish.value is not None:
        full = f"{_OPERATORS[wish.op]} {_wanted(field, wish.value)}".strip()
        partly = " or ".join(f"{option} for {share}%" for option, share in wish.partly.items())
        return ", or partly ".join(filter(None, [full, partly]))
    if wish.good:
        return f"from {_wanted(field, wish.good[0])} to {_wanted(field, wish.good[1])}"
    return f"best at {_wanted(field, wish.ideal)}, and of no use at {_wanted(field, wish.worst)}"


def _differing(key: str, stated: list[StatedView]) -> list[str]:
    """What each source says, when they do not agree."""
    first = stated[0].value
    if all(_agree(key, first, one.value) for one in stated[1:]):
        return []
    return [
        f"{one.source or 'you'} {'says' if one.model_found_it_in else 'states'} {_number(key, one.value)}"
        + (f" in the {one.model_found_it_in}" if one.model_found_it_in else "")
        for one in stated
    ]


def _agree(key: str, one: PlainValue, other: PlainValue) -> bool:
    if isinstance(one, (int, float)) and isinstance(other, (int, float)) and not key.endswith("_year"):
        return abs(one - other) <= _NEAR * max(abs(one), abs(other))
    return one == other


def _said(field: Field, value: PlainValue) -> str:
    return f"{in_english(field.label)}: {_with_unit(field, value)}"


def _with_unit(field: Field, value: PlainValue) -> str:
    unit = f" {field.unit}" if field.unit and field.unit != "year" else ""
    return f"{_number(field.key, value)}{unit}"


def _number(key: str, value: PlainValue) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (int, float)) and not key.endswith("_year"):
        return f"{value:,}"
    return str(value)


def register_facts(found: Surroundings) -> Iterator[str]:
    """What the registers say that a listing can also claim, one sentence each."""
    if found.buildings and (buildings := found.buildings.found):
        yield from _about_the_home(buildings.main)
        unit = buildings.unit
        for name, number in [
            ("living area in m²", unit.living_area),
            ("number of rooms", unit.rooms),
            ("number of bathrooms", unit.bathrooms),
            ("number of toilets", unit.toilets),
            ("basement in m²", buildings.basement),
            ("basement that is approved to live in, in m²", buildings.basement_to_live_in),
            ("attic in use, in m²", buildings.used_attic),
        ]:
            if number is not None:
                yield f"The building register (BBR), {name}: {number:,}"
        for other in buildings.others:
            size = f" of {other.area:,} m²" if other.area is not None else ""
            yield f"The building register (BBR) has another building: {_words(other.kind)}{size}"
    if found.property and (land := found.property.found) and land.plot_size is not None:
        yield f"The cadastre (Matriklen), plot size in m²: {land.plot_size:,}"
    if found.plans and (plans := found.plans.found):
        for plan in plans.adopted:
            yield f"Local plan {plan.number} holds here: {plan.name}{f' ({plan.use})' if plan.use else ''}"
        for plan in plans.proposed:
            yield f"Local plan {plan.number} is proposed here: {plan.name}"
    if found.heritage and (heritage := found.heritage.found):
        yield f"The building is {'' if heritage.is_listed else 'not '}listed (fredet)"
        if heritage.preservation_value is not None:
            yield f"Its preservation value is {heritage.preservation_value}, from 1 (highest) to 9 (lowest)"
    yield from _about_the_place(found)
    if found.valuation and (valuation := found.valuation.found):
        yield f"The public valuation of {valuation.year} is {valuation.property_value:,} kr."


def _about_the_home(main: Building) -> Iterator[str]:
    for name, value in [
        ("build year", main.build_year),
        ("year of the last rebuilding or extension", main.rebuilt_year),
        ("number of floors", main.floors),
        ("walls", main.walls),
        ("roof", main.roof),
        ("heating", main.heating),
        ("extra heating", main.extra_heating),
        ("garage inside the building, in m²", main.garage),
        ("carport on the building, in m²", main.carport),
    ]:
        if value is not None:
            yield f"The building register (BBR), {name}: {value}"


def _about_the_place(found: Surroundings) -> Iterator[str]:
    if found.water and (water := found.water.found):
        for threat, name in ((WaterThreat.FLOOD, "flooding"), (WaterThreat.EROSION, "erosion")):
            if threat in water.threats:
                yield f"The municipality has marked this place for {name}"
        if water.hollow:
            yield f"Rain can collect at the home, up to {water.hollow.depth} m deep"
    if found.nature and (nature := found.nature.found):
        kinds = [str(one.type).replace("_", " ") for one in nature.areas] + ["stream"] * nature.has_stream
        if kinds:
            yield f"Protected nature (§ 3) is registered on the plot: {', '.join(dict.fromkeys(kinds))}"
    if found.open_water and (open_water := found.open_water.found):
        kinds = [one.type.value for one in open_water.waters if one.distance == 0 and not one.is_protected]
        if kinds:
            yield f"Not registered as protected, but on the plot: {', '.join(dict.fromkeys(kinds))}"
    if found.soil and (soil := found.soil.found):
        on_plot = [status for one in soil.cases if one.on_plot for status in one.statuses]
        if on_plot:
            yield f"The plot is registered for contaminated soil: {', '.join(dict.fromkeys(on_plot))}"
        if soil.in_classified_area:
            yield "The plot is in an area with lightly contaminated soil"
    if found.noise and (noise := found.noise.found):
        for name, level in (
            ("roads", noise.road),
            ("the railway", noise.rail),
            ("an airport", noise.airport),
        ):
            if level.day is not None:
                yield f"The noise map gives at least {level.day} dB from {name} by day"
            elif level.nearby is not None:
                yield (
                    f"The noise map gives less than {FIRST_STEP} dB from {name} at the home, and at least "
                    f"{level.nearby} dB within 50 m. Listen at each side of the plot"
                )


def _words(name: str) -> str:
    return name.replace("_", " ")
