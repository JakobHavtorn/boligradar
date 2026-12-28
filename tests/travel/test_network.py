import pytest

from boligradar.travel.network import NetworkError, build_network, find_network


def test_builds_a_network_and_removes_the_file(network):
    assert network.info.day.isoformat() == "2026-01-02"
    assert network.info.size > 0
    folder = network.tiles.parent
    assert {file.name for file in folder.iterdir()} == {"tiles", "places.sqlite3", "info.json"}
    assert [one.name for one in folder.parent.iterdir()] == [folder.name]


def test_a_file_that_is_no_map_leaves_the_earlier_network(tmp_path, roads_file):
    build_network(tmp_path, lambda file: file.write_bytes(roads_file))
    before = find_network(tmp_path)
    with pytest.raises(NetworkError):
        build_network(tmp_path, lambda file: file.write_bytes(b"something else" * 100))
    assert find_network(tmp_path).tiles == before.tiles
    assert len(list(tmp_path.iterdir())) == 1


def test_a_register_without_an_answer_leaves_the_earlier_network(tmp_path, roads_file):
    build_network(tmp_path, lambda file: file.write_bytes(roads_file), get_daycares=lambda: [(9.5, 56.0)])
    downloaded: list[object] = []

    def no_answer():
        raise NetworkError("The register did not answer.")

    with pytest.raises(NetworkError):
        build_network(tmp_path, downloaded.append, get_daycares=no_answer)
    assert downloaded == []
    assert find_network(tmp_path).info.all_daycares


def test_a_newer_network_takes_the_place_of_the_old_one(tmp_path, roads_file):
    build_network(tmp_path, lambda file: file.write_bytes(roads_file))
    before = find_network(tmp_path)
    build_network(tmp_path, lambda file: file.write_bytes(roads_file))
    assert find_network(tmp_path).tiles != before.tiles
    assert len(list(tmp_path.iterdir())) == 1


class Stopped(Exception):
    pass


def test_the_user_can_stop_it_while_it_builds(tmp_path, roads_file):
    def stop():
        raise Stopped

    with pytest.raises(Stopped):
        build_network(tmp_path, lambda file: file.write_bytes(roads_file), stop)
    assert list(tmp_path.iterdir()) == []
