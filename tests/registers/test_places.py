"""The registers that tell what is at the place of a home."""

import os
from datetime import date
from decimal import Decimal

import pytest
from tests.registers.fake_datafordeler import FakeDatafordeler
from tests.registers.map_answers import SITE, MapAnswers

from boligradar.model import Heritage, WaterThreat
from boligradar.registers.base import Found, NotFound, Unavailable
from boligradar.registers.coordinates import to_degrees
from boligradar.registers.heritage import HeritageRegister
from boligradar.registers.plans import PlanRegister
from boligradar.registers.soil import SoilRegister
from boligradar.registers.water import WaterRegister

LIVE = "BOLIGRADAR_LIVE_MAP_SERVICES"


def rules(**numbers):
    """The numbers of a plan or a part, as the register gives them. What it does not state is None."""
    by_use = {f"{name}{at}": None for name in ("bygpct", "maxetage", "maxbhjd") for at in (1, 2, 3)}
    empty = dict.fromkeys(("bebygpct", "maxetager", "maxbygnhjd", "zonestatus"))
    return empty | by_use | numbers


def plan(number, **changes):
    return {
        **rules(),
        "planid": number,
        "plannr": str(number),
        "plannavn": f"Opdigtet plan {number} ",
        "anvendelsegenerel": "Boligområde",
        "doklink": f"https://plan.example/{number}.pdf",
        **changes,
    }


def proposal(number):
    return plan(number, datostart=20261102, datoslut=20270111)


def ask_plans(**layers):
    answers = MapAnswers(**layers)
    [answer] = PlanRegister(500, answers.service).lookup([SITE])
    return answer, answers.asked


def test_reads_the_plans_at_the_home_and_the_proposals_near_it():
    def proposals(question):
        is_near = question["cql_filter"].startswith("DWITHIN")
        return [proposal(2), proposal(3)] if is_near else [proposal(2)]

    answer, asked = ask_plans(
        theme_pdk_lokalplan_vedtaget=[plan(1, datoikraft=20041123)], theme_pdk_lokalplan_forslag=proposals
    )
    found = answer.value
    [adopted] = found.adopted
    assert (adopted.number, adopted.name, adopted.use) == ("1", "Opdigtet plan 1", "Boligområde")
    assert (adopted.since, adopted.until) == (date(2004, 11, 23), None)
    [proposed] = found.proposed
    assert (proposed.number, proposed.since, proposed.until) == ("2", date(2026, 11, 2), date(2027, 1, 11))
    # A proposal at the home itself is not repeated as a nearby one.
    assert [one.number for one in found.nearby] == ["3"]
    assert found.near == 500
    assert ",500,meters)" in asked[-1]["cql_filter"]


def part(plan_number, name, **numbers):
    return {"lokplan_id": plan_number, "delnr": name, **rules(**numbers)}


def rules_with(plan_, parts_at_home, all_parts):
    """The rules of one plan, with these parts at the home and in the whole plan."""

    def parts(question):
        return parts_at_home if "INTERSECTS" in question["cql_filter"] else all_parts

    answer, _ = ask_plans(theme_pdk_lokalplan_vedtaget=[plan_], theme_pdk_lokalplandelomraade_vedtaget=parts)
    return answer.value.adopted[0].rules


WITH_NUMBERS = plan(1, datoikraft=None, bebygpct=30, maxbygnhjd=8.5, zonestatus="Byzone")


def test_reads_what_a_plan_allows():
    found = rules_with(WITH_NUMBERS, [], [])
    assert (found.share, found.floors, found.height, found.zone) == (30, None, Decimal("8.5"), "Byzone")
    assert (found.part, found.is_part_unknown, found.differs_by_use) == (None, False, False)


def test_the_part_with_the_home_counts():
    own, other_plan = part(1, "II", bebygpct=0, maxetage1=2), part(7, "I", bebygpct=90)
    found = rules_with(WITH_NUMBERS, [own, other_plan], [own])
    assert (found.part, found.share, found.height) == ("II", 0, Decimal("8.5"))
    assert (found.is_part_unknown, found.differs_by_use) == (False, True)


@pytest.mark.parametrize("at_home", [[], [part(1, "I"), part(1, "II", bebygpct=90)]])
def test_a_plan_says_so_when_we_cannot_tell_which_part_it_is(at_home):
    found = rules_with(WITH_NUMBERS, at_home, [part(1, "I")])
    assert (found.part, found.is_part_unknown, found.share) == (None, True, 30)


def test_a_place_without_a_plan_is_an_answer():
    answer, _ = ask_plans()
    assert isinstance(answer, Found)
    assert (answer.value.adopted, answer.value.proposed, answer.value.nearby) == ((), (), ())


def test_only_a_web_address_becomes_a_link():
    answer, _ = ask_plans(
        theme_pdk_lokalplan_vedtaget=[plan(1, datoikraft=None, doklink="javascript:alert(1)")]
    )
    assert answer.value.adopted[0].url is None
    assert answer.value.adopted[0].since is None


def test_a_plan_in_another_form_is_not_read_as_no_plan():
    answer, _ = ask_plans(theme_pdk_lokalplan_vedtaget=[{"planid": 1}])
    assert isinstance(answer, Unavailable)


def building(address, value=-1, is_listed=False):
    return {"adresse": address, "bevaringsvaerdi": value, "fredet": is_listed}


@pytest.mark.parametrize(
    ("buildings", "expected"),
    [
        ([building("Prøvevej 4", 3)], Found(Heritage(is_listed=False, preservation_value=3))),
        # A shed under the same address does not hide the value of the house.
        (
            [building("Prøvevej 4"), building("Prøvevej 4", 5), building("Prøvevej 4", 2)],
            Found(Heritage(is_listed=False, preservation_value=2)),
        ),
        ([building("Prøvevej 4", is_listed=True)], Found(Heritage(is_listed=True, preservation_value=None))),
        # A neighbour says nothing about the home, and neither does another letter.
        ([building("Prøvevej 6", 1, True), building("Prøvevej 4A", 1, True), building(None)], NotFound()),
        ([], NotFound()),
    ],
)
def test_reads_the_protection_of_the_building_with_the_same_address(buildings, expected):
    answers = MapAnswers(view_bygningslag=buildings)
    assert HeritageRegister(answers.service).lookup([SITE]) == [expected]


def hollow(depth, rain):
    return {"maxdybde_m": depth, "opfyld_mm": rain, "areal_m2": 120.5}


def ask_water(sites=(SITE,), **layers):
    answers = MapAnswers(**layers)
    return WaterRegister(answers.service, answers.service).lookup(list(sites)), answers.asked


def test_reads_the_hollow_that_fills_first():
    [answer], _ = ask_water(lavningermedattributter=[hollow(1.2, 200), hollow(0.4, 35.5)])
    assert (answer.value.hollow.depth, answer.value.hollow.rain) == (Decimal("0.4"), Decimal("35.5"))


def test_reads_what_the_municipality_has_marked():
    [answer], _ = ask_water(
        theme_pdk_oversvoemerosion_vedtaget=[
            {"omraadekode": 1165002},
            {"omraadekode": 1165001},
            {"omraadekode": 1165001},
        ]
    )
    assert set(answer.value.threats) == {WaterThreat.FLOOD, WaterThreat.EROSION}
    assert len(answer.value.threats) == 2
    assert answer.value.municipality_has_marks


@pytest.mark.parametrize("has_marks", [True, False])
def test_tells_a_missing_mark_from_a_municipality_that_marks_nothing(has_marks):
    def marks(question):
        is_about_all = question["cql_filter"] == "komnr=751"
        return [{"omraadekode": 1165001}] if is_about_all and has_marks else []

    answers, asked = ask_water([SITE, SITE], theme_pdk_oversvoemerosion_vedtaget=marks)
    assert [one.value.threats for one in answers] == [(), ()]
    assert [one.value.municipality_has_marks for one in answers] == [has_marks, has_marks]
    # One question about the municipality serves all its homes.
    assert sum(one["cql_filter"] == "komnr=751" for one in asked) == 1


def test_an_unknown_kind_of_mark_is_not_read_as_no_mark():
    [answer], _ = ask_water(theme_pdk_oversvoemerosion_vedtaget=[{"omraadekode": 1165003}])
    assert isinstance(answer, Unavailable)


def place(street, postcode, point):
    """A public place in Copenhagen."""
    known = {"street": street, "postcode": postcode, "municipality": "101", "point": point}
    return SITE.model_copy(update=known)


@pytest.mark.skipif(LIVE not in os.environ, reason=f"set {LIVE} to call the real services")
def test_the_real_services_still_answer_as_expected():
    """Public buildings and places only."""
    # The church Nikolaj Kunsthal in Copenhagen is listed.
    church = place("Nikolaj Plads 10", "1067", (12.5813, 55.6786))
    listed = church.model_copy(update={"street": "Nikolaj Plads 11"})
    [heritage] = HeritageRegister().lookup([listed])
    assert heritage.value.is_listed
    # The town hall square of Copenhagen has a large hollow, and Jernbanegade beside it a local plan.
    square = place("Rådhuspladsen 1", "1550", (12.5697, 55.6757))
    [plans], [water] = PlanRegister(1_500).lookup([square]), WaterRegister().lookup([square])
    assert isinstance(plans, Found)
    assert isinstance(water, Found)
    assert water.value.municipality_has_marks
    # The town classes its centre as lightly contaminated.
    service = FakeDatafordeler({"DAR_Husnummer": [{"id_lokalId": "house", "jordstykke": None}]}).service
    known = {"register_id": "house", "is_house_number": True, "point": to_degrees(723_850, 6_176_910)}
    [soil] = SoilRegister(service).lookup([square.model_copy(update=known)])
    assert soil.value.in_classified_area
    assert soil.value.cases
