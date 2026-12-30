import pytest
import shapely
import shapely.ops
from tests.registers import plot
from tests.registers.fake_datafordeler import live_service, needs_live_key
from tests.registers.map_answers import square
from tests.registers.plot import HOUSE, area, stream, surface

from boligradar.model import OpenWater, OpenWaterType
from boligradar.registers.base import NotFound, Unavailable
from boligradar.registers.coordinates import to_degrees
from boligradar.registers.open_water import OpenWaterRegister

LAKE, STREAM = OpenWaterType.LAKE, OpenWaterType.STREAM


def mapped(shape, **others):
    """An object of GeoDanmark, whose shapes have heights."""
    wkt = shapely.to_wkt(shapely.force_3d(shapely.geometry.shape(shape), 12.0))
    return {"id_lokalId": wkt, "status": "Anlagt", "geometri": {"wkt": wkt}, **others}


def lake(east_by, size=20, **others):
    return mapped(square(east_by, size), **others)


def line(east_by, kind="Almindelig"):
    return mapped(stream(east_by)["geometry"], vandloebstype=kind)


def ask(lakes=(), lines=(), areas=(), streams=(), **others):
    tables = {"GEODKV_Soe": list(lakes), "GEODKV_Vandloebsmidte": list(lines)}
    return plot.ask(OpenWaterRegister, areas, streams, **tables, **others)[0]


def found(*args, **others):
    return [
        (one.type, one.distance, one.on_plot, one.is_protected) for one in ask(*args, **others).value.waters
    ]


def test_a_lake_on_the_plot_and_one_near_it():
    """The plot ends 40 m to the east. A lake that starts 141 m to the east is too far away."""
    assert found([lake(100), lake(30), lake(141)]) == [(LAKE, 0, 200, False), (LAKE, 60, 0, False)]


def test_a_lake_of_the_neighbour_that_reaches_over_the_edge_is_only_near():
    assert found([lake(39.8)]) == [(LAKE, 1, 0, False)]


def test_a_lake_that_is_protected_counts_once():
    assert found([lake(10)], areas=[area(12)]) == [(LAKE, 0, 400, True)]


def test_a_lake_that_only_the_register_of_protected_nature_has():
    assert found([lake(10)], areas=[area(80), area(0, code=3)]) == [
        (LAKE, 0, 400, False),
        (LAKE, 40, 0, True),
    ]


@pytest.mark.parametrize(("east_by", "distance"), [(20, 0), (44, 0), (46, 6), (130, 90)])
def test_a_stream_at_the_edge_is_on_the_plot(east_by, distance):
    assert found(lines=[line(east_by)]) == [(STREAM, distance, 0, False)]


def test_a_stream_in_a_pipe_or_through_a_lake_is_not_there():
    assert found(lines=[line(20, "Rørlagt"), line(20, "Gennem sø"), line(150)]) == []
    assert found(lines=[line(20, "Rørlagt")], streams=[stream(22)]) == []


def test_each_stream_is_listed_with_its_own_distance_and_protection():
    """The two maps draw the same stream a few metres apart."""
    lines = [line(60), line(80), line(110)]
    assert found(lines=lines, streams=[stream(63), stream(135)]) == [
        (STREAM, 20, 0, True),
        (STREAM, 40, 0, False),
        (STREAM, 70, 0, False),
        (STREAM, 95, 0, True),
    ]
    assert found(streams=[stream(70)]) == [(STREAM, 30, 0, True)]


def test_the_pieces_of_a_stream_count_once():
    along = shapely.line_merge(shapely.geometry.shape(stream(60)["geometry"]))
    pieces = [shapely.ops.substring(along, *part, normalized=True) for part in ((0, 0.5), (0.5, 1))]
    lines = [mapped(shapely.geometry.mapping(one), vandloebstype="Almindelig") for one in pieces]
    assert found(lines=lines) == [(STREAM, 20, 0, False)]


def test_what_is_planned_or_gone_does_not_count():
    assert found([lake(0, status="Projekteret")]) == []


def test_each_lake_counts_once_for_two_parcels():
    parcels = [surface(0, 40), surface(400, 40, "q")]
    assert found([lake(10), lake(410)], surfaces=parcels) == [(LAKE, 0, 400, False)] * 2


def test_no_water_and_no_plot_are_different_answers():
    nothing = ask().value
    assert nothing.waters == ()
    assert not nothing.has(LAKE, on_plot=False)
    assert ask(land=None) == NotFound()


def test_a_fault_of_one_map_is_a_fault():
    assert isinstance(ask([{**lake(0), "geometri": {"wkt": "SKETCH"}}]), Unavailable)
    assert isinstance(ask(areas=[{"geometry": square(0)}]), Unavailable)


def test_has_tells_the_plot_from_what_is_near():
    near = ask([lake(100)], [line(20)]).value
    assert [near.has(LAKE, on_plot=True), near.has(LAKE, on_plot=False)] == [False, True]
    assert [near.has(STREAM, on_plot=True), near.has(STREAM, on_plot=False)] == [True, True]


@needs_live_key
def test_the_real_services_know_the_moat_of_a_castle():
    """Egeskov Castle is a public place."""
    service = live_service()
    [parcel] = service.touching("MAT_Lodflade", "jordstykkeLokalId", "POINT(594859 6115422)")
    [address] = service.find("DAR_Husnummer", "id_lokalId", jordstykke=parcel.values())[:1]
    site = HOUSE.model_copy(
        update={"register_id": address["id_lokalId"], "point": to_degrees(594_859, 6_115_422)}
    )
    [answer] = OpenWaterRegister(service).lookup([site])
    assert isinstance(answer.value.waters[0], OpenWater)
    assert answer.value.has(LAKE, on_plot=True)
    assert answer.value.has(STREAM, on_plot=True)
