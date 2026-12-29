import pytest
from tests.registers.fake_datafordeler import FakeDatafordeler, live_service, needs_live_key
from tests.registers.map_answers import SITE

from boligradar.registers.base import NotFound, Unavailable
from boligradar.registers.cadastre import CadastreRegister

HOUSE = SITE.model_copy(update={"register_id": "house", "is_house_number": True})
FLAT = SITE.model_copy(update={"register_id": "flat", "is_house_number": False})


def parcel(number, area, status="Gældende", land="77"):
    return {
        "id_lokalId": f"p{number}{status}",
        "matrikelnummer": number,
        "ejerlavLokalId": "d",
        "registreretAreal": area,
        "samletFastEjendomLokalId": land,
        "status": status,
    }


def land(number, status="Gældende", has_condominiums=False):
    return {
        "id_lokalId": "77",
        "BFEnummer": number,
        "hovedejendomOpdeltIEjerlejligh": has_condominiums,
        "status": status,
    }


def unit(key, address, status="6"):
    return {"id_lokalId": key, "adresseIdentificerer": address, "bygning": "b", "status": status}


def fake(**changes):
    tables = {
        "DAR_Adresse": [{"id_lokalId": "flat", "husnummer": "house", "status": "3"}],
        "DAR_Husnummer": [{"id_lokalId": "house", "jordstykke": "p12aGældende"}],
        "BBR_Enhed": [unit("u", "flat"), unit("old", "flat", status="10")],
        "MAT_Jordstykke": [parcel("12a", 640), parcel("12b", 60)],
        "MAT_SamletFastEjendom": [land(77)],
        "MAT_Ejerlav": [{"id_lokalId": "d", "ejerlavsnavn": "Prøveby"}],
        **changes,
    }
    return FakeDatafordeler(tables)


def ask(service=None, site=HOUSE):
    [answer] = CadastreRegister((service or fake()).service).lookup([site])
    return answer


def test_a_house_has_its_number_and_all_its_land():
    found = ask().value
    assert (found.number, found.land_number, found.has_own_land) == (77, 77, True)
    assert [(one.number, one.district) for one in found.parcels] == [("12a", "Prøveby"), ("12b", "Prøveby")]
    assert found.plot_size == 700


def test_a_pending_change_of_the_land_does_not_count():
    parcels = [parcel("12a", 300, "Foreløbig"), parcel("12a", 640)]
    service = fake(MAT_Jordstykke=parcels, MAT_SamletFastEjendom=[land(77, "Foreløbig"), land(77)])
    assert ask(service).value.plot_size == 640


@pytest.mark.parametrize("site", [HOUSE, FLAT])
def test_a_condominium_has_a_number_of_its_own_and_no_land(site):
    service = fake(
        MAT_SamletFastEjendom=[land(77, has_condominiums=True)],
        BBR_EnhedEjendomsrelation=[{"enhed": "u", "ejerlejlighed": "e"}],
        BBR_Ejendomsrelation=[{"id_lokalId": "e", "bfeNummer": 99}],
    )
    found = ask(service, site).value
    assert (found.number, found.land_number, found.plot_size) == (99, 77, None)


def test_a_building_on_the_land_of_another_has_no_plot():
    service = fake(
        BBR_BygningEjendomsrelation=[{"bygning": "b", "bygningPaaFremmedGrund": "f"}],
        BBR_Ejendomsrelation=[{"id_lokalId": "f", "bfeNummer": 98}],
    )
    found = ask(service).value
    assert (found.number, found.has_own_land, found.plot_size) == (98, False, None)


def test_several_dwellings_at_one_number_have_no_known_number():
    addresses = [{"id_lokalId": one, "husnummer": "house", "status": "3"} for one in ("flat", "other")]
    service = fake(
        DAR_Adresse=addresses,
        BBR_Enhed=[unit("u", "flat"), unit("v", "other")],
        MAT_SamletFastEjendom=[land(77, has_condominiums=True)],
    )
    assert ask(service).value.number is None


def test_a_place_without_land_is_not_found_and_a_strange_answer_is_a_fault():
    assert ask(fake(DAR_Husnummer=[{"id_lokalId": "house", "jordstykke": None}])) == NotFound()
    assert isinstance(ask(fake(DAR_Husnummer=[])), Unavailable)


@needs_live_key
def test_the_real_service_still_knows_the_town_hall_of_copenhagen():
    hall = HOUSE.model_copy(update={"register_id": "0a3f507a-ec01-32b8-e044-0003ba298018"})
    [answer] = CadastreRegister(live_service()).lookup([hall])
    assert (answer.value.number, answer.value.has_own_land) == (6033528, True)
    assert [one.district for one in answer.value.parcels] == ["Vestervold Kvarter, København"]
