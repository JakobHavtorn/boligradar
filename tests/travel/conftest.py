import pytest
from tests.travel.invented_roads import write_roads

from boligradar.travel.network import build_network, find_network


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
