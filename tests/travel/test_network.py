import shutil

import pytest

from boligradar.travel.network import NetworkError, build_network, find_network


def test_builds_a_network_and_keeps_the_roads_for_the_next(network):
    assert network.info.day.isoformat() == "2026-01-02"
    assert network.info.size > 0
    assert network.info.timetables is None
    folder = network.tiles.parent
    assert {file.name for file in folder.iterdir()} == {
        "tiles",
        "places.sqlite3",
        "info.json",
        "roads.osm.pbf",
    }
    assert [one.name for one in folder.parent.iterdir()] == [folder.name]


def test_a_network_with_timetables_has_public_transport_and_keeps_both_files(transit_network):
    timetables = transit_network.info.timetables
    assert (timetables.first.isoformat(), timetables.last.isoformat()) == ("2027-01-01", "2027-12-31")
    assert timetables.weekday.isoformat() == "2027-01-06"  # Tuesday 5 January has no bus
    assert timetables.changed == "Fri, 01 Jan 2027 06:00:00 GMT"
    assert any((transit_network.tiles / "3").rglob("*.gph"))  # the level of public transport
    folder = transit_network.tiles.parent
    assert {"roads.osm.pbf", "GTFS.zip"} <= {file.name for file in folder.iterdir()}
    assert not (folder / "transit").exists()


def test_new_timetables_need_no_new_roads(tmp_path, transit_network, timetables_file):
    build_network(tmp_path, transit_network.keep_roads, get_timetables=transit_network.keep_timetables)
    again = find_network(tmp_path)
    assert again.info.timetables == transit_network.info.timetables
    assert again.roads.stat().st_ino == transit_network.roads.stat().st_ino  # the same bytes, not a copy


def test_an_older_network_without_its_roads_cannot_be_built_again(tmp_path, network):
    old = find_network(network.tiles.parent.parent)
    folder = tmp_path / "older"
    shutil.copytree(old.tiles.parent, folder / old.tiles.parent.name)
    (folder / old.tiles.parent.name / "roads.osm.pbf").unlink()
    with pytest.raises(NetworkError, match="Download the roads"):
        build_network(tmp_path / "new", find_network(folder).keep_roads)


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
