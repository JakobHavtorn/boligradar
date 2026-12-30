import httpx2
from tests.registers.map_answers import SITE, MapAnswers, square

from boligradar.model import SchoolDistrict, SchoolDistricts
from boligradar.registers.base import Found, Unavailable
from boligradar.registers.map_service import MapService
from boligradar.registers.school_districts import SchoolDistrictRegister

LAYER = "fkg.t_5710_born_skole_dis"


def district(name, first=("0. klasse", 0), last="9. klasse", kind="Skole", status=3, east_by=-10):
    return {
        "udd_distrikt_navn": name,
        "udd_distrikt_type": kind,
        "starttrin": first[0],
        "starttrin_kode": first[1],
        "slutttrin": last,
        "statuskode": status,
        "geometry": square(east_by),
    }


def found(school, first, last, starts_at):
    return SchoolDistrict(school=school, first_grade=first, last_grade=last, starts_at=starts_at)


def ask(*districts):
    maps = MapAnswers(**{LAYER: list(districts)})
    [answer] = SchoolDistrictRegister(maps.service).lookup([SITE])
    return answer, maps.asked


def test_the_schools_of_the_districts_that_hold_the_home_the_youngest_grades_first():
    answer, asked = ask(
        district("Opdigtet  Skole_Udskoling", ("7. klasse", 7)),
        district("Opdigtet Skole", last="6. klasse"),
        district("Opdigtet Skole", last="6. klasse"),  # the municipality has one district in two parts
        district("Midtby", kind="Børne"),
        district("Gammel Skole", status=4),
        district("Nabo Skole", east_by=50),  # its box holds the home, and its shape does not
    )
    assert answer == Found(
        SchoolDistricts(
            districts=(
                found("Opdigtet Skole", "0. klasse", "6. klasse", 0),
                found("Opdigtet Skole_Udskoling", "7. klasse", "9. klasse", 7),
            )
        )
    )
    assert "bbox" in asked[0]
    assert "cql_filter" not in asked[0]


def test_a_home_in_no_district_is_in_none_and_not_without_a_school():
    answer, _ = ask(district("Nabo Skole", east_by=50))
    assert answer == Found(SchoolDistricts(districts=()))


def test_a_service_that_does_not_answer_gives_not_checked():
    failing = httpx2.MockTransport(lambda _: httpx2.Response(500))
    pauses: list[float] = []
    down = MapService("GeoFA", "https://map.example/wfs", failing, pauses.append)
    [answer] = SchoolDistrictRegister(down).lookup([SITE])
    assert isinstance(answer, Unavailable)


def test_an_answer_of_another_form_gives_not_checked():
    answer, _ = ask({**district("Opdigtet Skole"), "starttrin_kode": "nul"})
    assert isinstance(answer, Unavailable)
