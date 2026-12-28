import pytest
from tests.registers.fake_datafordeler import FakeDatafordeler
from tests.registers.map_answers import SITE, MapAnswers, square

from boligradar.model import SoilNuance, SoilStatus
from boligradar.registers.base import Unavailable
from boligradar.registers.soil import SoilRegister

HOUSE = SITE.model_copy(update={"register_id": "house", "is_house_number": True})


def area(number, east_by, parcels=None, **more):
    return {
        "Lokalitetsnr": number,
        "Lokalitetsnavn": f"Opdigtet  renseri {number} ",
        "Lokalitetsejerlavkode": 77 if parcels else None,
        "Lokalitetsmatrikler": parcels,
        "geometry": square(east_by),
        **more,
    }


def ask(*, land="p", v1=(), v2=(), nuances=(), classes=()):
    parcel = {"ejerlavLokalId": "d", "registreretAreal": 700, "samletFastEjendomLokalId": "7"}
    service = FakeDatafordeler(
        {
            "DAR_Husnummer": [{"id_lokalId": "house", "jordstykke": land}],
            "MAT_Jordstykke": [
                {"id_lokalId": "p", "matrikelnummer": "1a", "status": "Gældende", **parcel},
                {"id_lokalId": "q", "matrikelnummer": "1b", "status": "Gældende", **parcel},
            ],
            "MAT_Ejerlav": [{"id_lokalId": "d", "ejerlavskode": 77}],
        }
    ).service
    layers = {"View_V1Flader": v1, "View_V2Flader": v2, "View_NuanceringsFlader": nuances}
    maps = MapAnswers(**layers, omr_klassificering=[{"Statuskode": 3, "Ana_krkode": one} for one in classes])
    [answer] = SoilRegister(service, maps.service, maps.service).lookup([HOUSE])
    return answer


def test_a_case_on_the_plot_and_a_case_near_it():
    found = ask(v1=[area("far", 60)], v2=[area("here", -5)]).value
    [here, far] = found.cases
    assert (here.number, here.name, here.on_plot, here.distance) == ("here", "Opdigtet renseri here", True, 0)
    assert (here.statuses, far.statuses) == ((SoilStatus.DOCUMENTED,), (SoilStatus.SUSPECTED,))
    assert (far.on_plot, far.distance) == (False, 60)


def test_a_case_that_names_the_parcel_is_on_the_plot_also_away_from_the_door():
    """One case can have an area for each parcel, and the nearest area can be that of a neighbour."""
    [case] = ask(v2=[area("one", 10, "9x"), area("one", 30, "2c; 1b")]).value.cases
    assert (case.on_plot, case.distance) == (True, 10)


def test_the_same_parcel_number_in_another_district_is_another_parcel():
    [case] = ask(v2=[area("one", 10, "1a", Lokalitetsejerlavkode=78)]).value.cases
    assert not case.on_plot


def test_both_levels_of_one_case_and_its_worst_nuance():
    nuances = [area("one", 5, Nuanceringsstatus=text) for text in ("F2 Nuanceret", "F0 Nuanceret")]
    [case] = ask(v1=[area("one", 40)], v2=[area("one", 5)], nuances=nuances).value.cases
    assert case.statuses == (SoilStatus.DOCUMENTED, SoilStatus.SUSPECTED)
    assert (case.nuance, case.distance) == (SoilNuance.CAN_HARM, 5)


@pytest.mark.parametrize(("classes", "expected"), [([], False), ([1], False), ([2], True), ([1, 3], True)])
def test_the_class_of_the_area(classes, expected):
    """Class 1 is where the municipality says that the soil is clean enough."""
    assert ask(classes=classes).value.in_classified_area is expected


def test_the_link_to_the_report_needs_a_parcel():
    assert ask().value.report_url == "https://jord.miljoeportal.dk/report/?elav=77&matrnr=1a"
    assert ask(land=None).value.report_url is None


def test_an_unknown_nuance_or_shape_is_a_fault_and_not_a_clean_plot():
    strange = area("one", 5, Nuanceringsstatus="F9 Nuanceret")
    assert isinstance(ask(v2=[area("one", 5)], nuances=[strange]), Unavailable)
    line = area("one", 5) | {"geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 1]]}}
    assert isinstance(ask(v2=[line]), Unavailable)
