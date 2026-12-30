from datetime import date

import pytest
from tests.travel.invented_roads import write_roads
from tests.travel.invented_timetables import BUS_ROAD, write_timetables

from boligradar.travel.network import build_network, find_network
from boligradar.travel.timetables import read_timetable


@pytest.fixture(scope="session")
def roads_file(tmp_path_factory):
    file = tmp_path_factory.mktemp("roads") / "town.osm.pbf"
    write_roads(file)
    return file.read_bytes()


@pytest.fixture(scope="session")
def network(tmp_path_factory, roads_file):
    folder = tmp_path_factory.mktemp("network")
    build_network(folder, lambda file: file.write_bytes(roads_file))
    return find_network(folder)


@pytest.fixture(scope="session")
def timetables_file(tmp_path_factory):
    file = tmp_path_factory.mktemp("timetables") / "GTFS.zip"
    write_timetables(file)
    return file


@pytest.fixture(scope="session")
def transit_network(tmp_path_factory, timetables_file):
    """The invented town with a road of its own for a bus line."""
    folder = tmp_path_factory.mktemp("transit")
    roads = folder / "with-bus.osm.pbf"
    write_roads(roads, outlines=BUS_ROAD)

    def get_timetables(file):
        file.write_bytes(timetables_file.read_bytes())
        return read_timetable(file, "Fri, 01 Jan 2027 06:00:00 GMT", date(2027, 1, 1))

    build_network(folder, lambda file: file.write_bytes(roads.read_bytes()), get_timetables=get_timetables)
    return find_network(folder)
