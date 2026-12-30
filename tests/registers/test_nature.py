import pytest
from tests.registers.fake_datafordeler import FakeDatafordeler, live_service, needs_live_key
from tests.registers.map_answers import SITE, MapAnswers, square

from boligradar.model import NatureType
from boligradar.registers.base import NotFound, Unavailable
from boligradar.registers.coordinates import to_degrees, to_metres
from boligradar.registers.nature import NatureRegister

HOUSE = SITE.model_copy(update={"register_id": "house", "is_house_number": True})
EAST, NORTH = to_metres(*SITE.point)


def surface(east_by, size, parcel="p", status="Gældende"):
    """The outline of a parcel, a square from so many metres east of the home."""
    [[ring]] = square(east_by, size)["coordinates"]
    corners = ", ".join(f"{x} {y}" for x, y in ring)
    return {"jordstykkeLokalId": parcel, "status": status, "geometri": {"wkt": f"POLYGON (({corners}))"}}


def area(east_by, code=6, size=20, status=3):
    entry = {"Objekt_id": f"{east_by}/{code}", "Natyp_kode": code, "Statuskode": status}
    return {**entry, "geometry": square(east_by, size)}


def stream(east_by, status=3):
    line = [[EAST + east_by, NORTH - 100], [EAST + east_by, NORTH + 100]]
    return {"Statuskode": status, "geometry": {"type": "MultiLineString", "coordinates": [line]}}


def ask(areas=(), streams=(), *, land="p", surfaces=None):
    """The plot is a square of 40 m, from the home to the east."""
    parcel = {"ejerlavLokalId": "d", "registreretAreal": 1600, "samletFastEjendomLokalId": "7"}
    service = FakeDatafordeler(
        {
            "DAR_Husnummer": [{"id_lokalId": "house", "jordstykke": land}],
            "MAT_Jordstykke": [
                {"id_lokalId": one, "matrikelnummer": one, "status": "Gældende", **parcel} for one in "pq"
            ],
            "MAT_Lodflade": [surface(0, 40)] if surfaces is None else surfaces,
        }
    ).service
    maps = MapAnswers(bes_naturtyper=areas, bes_vandloeb=streams)
    [answer] = NatureRegister(service, maps.service).lookup([HOUSE])
    return answer, maps


def test_a_lake_and_a_meadow_on_the_plot():
    """A part of the meadow lies on the land of a neighbour, and does not count."""
    found = ask([area(5, size=10), area(30, code=1)])[0].value
    assert [(one.type, one.on_plot) for one in found.areas] == [
        (NatureType.MEADOW, 200),
        (NatureType.LAKE, 100),
    ]
    assert (found.has_lake, found.has_stream, found.share) == (True, False, 19)


def test_what_a_neighbour_has_does_not_count():
    found = ask([area(39.8), area(60)], [stream(50)])[0].value
    assert (found.areas, found.share, found.has_lake, found.has_stream) == ((), 0, False, False)


def test_nature_near_the_plot():
    """The plot ends 40 m to the east, so 100 m from it is 140 m to the east."""
    found = ask([area(5, code=3), area(100), area(120, code=1), area(139.8, code=2)], [stream(139)])[0].value
    assert [one.type for one in found.areas] == [NatureType.BOG]
    assert set(found.types_nearby) == {NatureType.BOG, NatureType.LAKE, NatureType.MEADOW}
    assert (found.has_stream, found.has_stream_nearby, found.is_nearby) == (False, True, True)
    far = ask([area(141)], [stream(141)])[0].value
    assert (far.types_nearby, far.has_stream_nearby, far.is_nearby) == ((), False, False)


@pytest.mark.parametrize(("east_by", "expected"), [(20, True), (44, True), (46, False)])
def test_a_stream_counts_on_the_plot_and_at_its_edge(east_by, expected):
    assert ask(streams=[stream(east_by)])[0].value.has_stream is expected


def test_a_proposal_does_not_count_and_an_unknown_type_does():
    found = ask([area(0, status=2), area(20, code=0)], [stream(20, status=0)])[0].value
    assert [one.type for one in found.areas] == [NatureType.UNKNOWN]
    assert not found.has_stream


def test_areas_over_each_other_and_a_small_one():
    twice = ask([area(0), area(0, code=3)])[0].value
    assert (len(twice.areas), twice.share) == (2, 25)
    assert ask([area(0, size=3.2)])[0].value.share == 1


def test_all_parcels_count_and_each_area_once():
    parcels = [surface(0, 40), surface(60, 40, "q"), surface(200, 40, "q", status="Historisk")]
    answer, maps = ask([area(70), area(210)], surfaces=parcels)
    assert [one.on_plot for one in answer.value.areas] == [400]
    assert [one["cql_filter"].count("BBOX") for one in maps.asked] == [2, 2]
    many = [surface(50 * number, 40) for number in range(21)]
    answer, maps = ask([area(0)], surfaces=many)
    assert len(answer.value.areas) == 1
    assert [one["cql_filter"].count("BBOX") for one in maps.asked] == [20, 1, 20, 1]


def test_a_home_without_land_or_outline_is_not_a_plot_without_nature():
    assert ask(land=None)[0] == NotFound()
    assert ask(surfaces=[])[0] == NotFound()


def test_a_strange_or_cut_off_answer_is_a_fault():
    strange = {**area(0), "geometry": {"type": "Sketch"}}
    assert isinstance(ask([strange])[0], Unavailable)
    assert isinstance(ask([{"geometry": square(0)}])[0], Unavailable)
    assert isinstance(ask(streams=[{"geometry": None}])[0], Unavailable)
    assert isinstance(ask([area(0)] * 1000)[0], Unavailable)


@needs_live_key
def test_the_real_services_know_the_moat_of_a_castle():
    """Egeskov Castle, a public place, has lakes and streams on its land."""
    service = live_service()
    here = to_degrees(594_859, 6_115_422)
    [parcel] = service.touching("MAT_Lodflade", "jordstykkeLokalId", "POINT(594859 6115422)")
    assert service.find("MAT_Lodflade", "status geometri {wkt}", jordstykkeLokalId=parcel.values())
    [address] = service.find("DAR_Husnummer", "id_lokalId", jordstykke=parcel.values())[:1]
    site = HOUSE.model_copy(update={"register_id": address["id_lokalId"], "point": here})
    [answer] = NatureRegister(service).lookup([site])
    assert answer.value.has_lake
    assert answer.value.has_stream
