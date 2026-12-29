import pytest
from tests.registers.fake_datafordeler import FakeDatafordeler, live_service, needs_live_key
from tests.registers.map_answers import SITE

from boligradar.model import BuildingKind, Heating, Roof
from boligradar.registers import buildings
from boligradar.registers.base import NotFound, Unavailable
from boligradar.registers.buildings import BuildingRegister

HOUSE = SITE.model_copy(update={"register_id": "house", "is_house_number": True})


def row(columns, **known):
    """A row with nothing but `known`. A name can leave out what stands after the number of the column."""
    names = columns.split()
    full = {next(name for name in names if name.startswith(short)): value for short, value in known.items()}
    return dict.fromkeys(names) | full


def building(key="main", use="120", status="6", **known):
    return row(buildings._BUILDING, id_lokalId=key, status=status, grund="g", byg021=use, **known)


def floor(kind, area, status="6", **known):
    return {"bygning": "main"} | row(buildings._FLOOR, status=status, eta020=area, eta025=kind, **known)


def unit(**known):
    entry = row(buildings._UNIT, id_lokalId="u", bygning="main", **known)
    return {"adresseIdentificerer": "address", "status": "6"} | entry


def fake(*others, main=None, **changes):
    tables = {
        "DAR_Adresse": [{"id_lokalId": "address", "husnummer": "house", "status": "3"}],
        "BBR_Enhed": [unit(enh027=140, enh031=5, enh065=2, enh066=1)],
        "BBR_Bygning": [main or building(byg026=1962), *others],
        "DAR_Husnummer": [{"id_lokalId": "house", "jordstykke": "p"}],
        "MAT_Jordstykke": [
            {
                "id_lokalId": "p",
                "matrikelnummer": "1a",
                "ejerlavLokalId": "d",
                "registreretAreal": 700,
                "samletFastEjendomLokalId": "7",
                "status": "Gældende",
            }
        ],
        "MAT_SamletFastEjendom": [
            {"id_lokalId": "7", "BFEnummer": 7, "hovedejendomOpdeltIEjerlejligh": False, "status": "Gældende"}
        ],
        "MAT_Ejerlav": [{"id_lokalId": "d", "ejerlavsnavn": "Prøveby"}],
        **changes,
    }
    return FakeDatafordeler(tables)


def ask(service):
    [answer] = BuildingRegister(service.service).lookup([HOUSE])
    return answer


def test_finds_the_dwelling_and_its_building():
    main = building(byg026=1962, byg027=1998, byg032="1", byg033="5", byg054=1, byg056="1", byg058="2")
    found = ask(fake(main=main)).value
    assert (found.unit.living_area, found.unit.rooms, found.unit.bathrooms, found.unit.toilets) == (
        140,
        5,
        1,
        2,
    )
    assert (found.main.build_year, found.main.rebuilt_year, found.main.floors) == (1962, 1998, 1)
    assert (found.main.walls, found.main.roof, found.main.heating) == ("Brick", Roof.CLAY, Heating.DISTRICT)
    assert found.main.extra_heating == "Wood stove or similar, with a chimney"


def test_history_plans_and_mistakes_do_not_count():
    garage = building("garage", "910", byg041=30)
    ignored = [building(status, "910", status=status, byg041=50) for status in ("3", "10", "11", "14")]
    floors = [floor("2", 60), floor("2", 99, status="10")]
    found = ask(fake(garage, *ignored, BBR_Etage=floors)).value
    assert [(one.kind, one.footprint) for one in found.others] == [(BuildingKind.GARAGE, 30)]
    assert found.basement == 60


def test_the_floors_tell_the_basement_and_the_used_attic():
    floors = [floor("0", 100), floor("2", 80, eta023=30), floor("1", 60, eta021=50)]
    found = ask(fake(BBR_Etage=floors)).value
    assert (found.basement, found.basement_to_live_in, found.used_attic) == (80, 30, 50)


def test_buildings_on_shared_land_are_not_those_of_the_home():
    shared = [
        {"id_lokalId": "7", "BFEnummer": 7, "hovedejendomOpdeltIEjerlejligh": True, "status": "Gældende"}
    ]
    assert ask(fake(building("garage", "910"), MAT_SamletFastEjendom=shared)).value.others == ()


@pytest.mark.parametrize(
    ("installation", "fuel", "expected"),
    [
        ("1", None, Heating.DISTRICT),
        ("5", None, Heating.HEAT_PUMP),
        ("2", "7", Heating.GAS),
        ("2", "3", Heating.OIL),
        ("6", "4", Heating.SOLID),
        # Central heating without a known fuel is not one of the known kinds.
        ("2", None, Heating.OTHER),
        ("9", None, Heating.NONE),
        (None, None, None),
        ("77", None, None),
    ],
)
def test_the_kind_of_heating(installation, fuel, expected):
    main = building(byg056=installation, byg057=fuel)
    assert ask(fake(main=main)).value.main.heating is expected


def test_the_heating_can_stand_on_the_dwelling():
    service = fake(main=building(byg056="99"), BBR_Enhed=[unit(enh051="7")])
    assert ask(service).value.main.heating is Heating.ELECTRIC


@pytest.mark.parametrize(
    ("known", "expected"),
    [
        ({"byg033": "3"}, True),
        ({"byg033": "5", "byg035": "3"}, True),
        ({"byg033": "90", "byg036": "2"}, True),
        ({"byg033": "10"}, False),
        ({"byg033": "5", "byg036": "1"}, False),
        ({}, False),
    ],
)
def test_a_roof_that_can_have_asbestos(known, expected):
    assert ask(fake(main=building(**known))).value.main.can_have_asbestos_roof is expected


def test_a_year_of_rebuilding_before_the_building_is_a_mistake():
    assert ask(fake(main=building(byg026=1962, byg027=1950))).value.main.rebuilt_year is None
    unknown = ask(fake(main=building(byg026=1000, byg027=1000))).value.main
    assert (unknown.build_year, unknown.rebuilt_year) == (None, None)


def test_no_dwelling_or_several_is_not_found_and_a_missing_building_is_a_fault():
    assert ask(fake(BBR_Enhed=[])) == NotFound()
    assert ask(fake(BBR_Enhed=[unit(), unit()])) == NotFound()
    assert isinstance(ask(fake(BBR_Bygning=[])), Unavailable)


@needs_live_key
def test_the_real_service_still_has_all_the_columns():
    """The town hall of Copenhagen."""
    find, hall = live_service().find, "78fcbe68-49a7-4913-b3b4-4b041c588bda"
    [entry] = find("BBR_Bygning", buildings._BUILDING, id_lokalId=[hall])
    assert entry["byg026Opfoerelsesaar"] == 1898
    assert find("BBR_Etage", buildings._FLOOR, bygning=[hall])
    find("BBR_Enhed", buildings._UNIT, bygning=[hall])
