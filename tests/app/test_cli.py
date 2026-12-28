from collections import Counter

import pytest
import uvicorn
from tests.app.fake_source import FakeSource, listing

from boligradar.app import cli
from boligradar.app.database import Database
from boligradar.app.home_store import HomeStore
from boligradar.app.settings import DATABASE_FILE, MAP_FILE
from boligradar.app.source_list import Sources
from boligradar.basemap.download import DownloadError
from boligradar.model import HomeType
from boligradar.sources.base import SourceBlocked


def stored_homes(folder):
    return HomeStore(Database(folder / DATABASE_FILE)).all()


def test_demo_fills_the_database(tmp_path, capsys):
    assert cli.main(["--data", str(tmp_path), "demo", "--count", "5"]) == 0
    homes = stored_homes(tmp_path)
    # Five houses, an apartment for each four of them, and one of the other types for each two.
    houses = {HomeType.HOUSE, HomeType.TERRACED_HOUSE}
    assert Counter("house" if home.home_type in houses else home.home_type for home in homes) == {
        "house": 5,
        HomeType.APARTMENT: 1,
        HomeType.HOLIDAY_HOME: 1,
        HomeType.COOPERATIVE_HOME: 1,
    }
    assert any(home.fields.owner_cost for home in homes)


def test_collect_stores_the_homes_of_each_area(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        cli, "enabled_sources", lambda settings: Sources({"fake": lambda: FakeSource(listing(1))})
    )
    arguments = ["--data", str(tmp_path), "collect", "--postcode", "8000", "--municipality", "aarhus"]
    assert cli.main(arguments) == 0
    [home] = stored_homes(tmp_path)
    assert {str(area) for area in home.areas} == {"postcode:8000", "municipality:751"}


def test_collect_takes_the_home_types_that_the_user_names(tmp_path, monkeypatch):
    homes = [listing(1), listing(2, home_type=HomeType.APARTMENT)]
    monkeypatch.setattr(
        cli, "enabled_sources", lambda settings: Sources({"fake": lambda: FakeSource(*homes)})
    )
    arguments = ["--data", str(tmp_path), "collect", "--postcode", "8000"]
    assert cli.main(arguments) == 0
    assert [home.home_type for home in stored_homes(tmp_path)] == [HomeType.HOUSE]
    assert cli.main([*arguments, "--type", "apartment"]) == 0
    assert [home.home_type for home in stored_homes(tmp_path)] == [HomeType.HOUSE, HomeType.APARTMENT]


def test_collect_reports_a_source_that_refuses(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        cli,
        "enabled_sources",
        lambda settings: Sources({"fake": lambda: FakeSource(SourceBlocked("answered 403"))}),
    )
    assert cli.main(["--data", str(tmp_path), "collect", "--postcode", "8000"]) == 1
    assert "answered 403" in capsys.readouterr().err


def test_collect_waits_for_nobody_when_another_collection_runs(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        cli, "enabled_sources", lambda settings: Sources({"fake": lambda: FakeSource(listing(1))})
    )
    with Database(tmp_path / DATABASE_FILE).collecting():
        assert cli.main(["--data", str(tmp_path), "collect", "--postcode", "8000"]) == 1
    assert "Another collection runs" in capsys.readouterr().err
    assert stored_homes(tmp_path) == []


@pytest.mark.parametrize("area", [[], ["--postcode", "80"], ["--municipality", "Atlantis"]])
def test_collect_needs_a_real_area(tmp_path, area):
    with pytest.raises(SystemExit):
        cli.main(["--data", str(tmp_path), "collect", *area])


def test_serve_listens_on_localhost_only(tmp_path, monkeypatch):
    started = {}
    monkeypatch.setattr(cli, "PAGE_FOLDER", tmp_path)
    monkeypatch.setattr(uvicorn, "run", lambda api, **options: started.update(options))
    assert cli.main(["--data", str(tmp_path), "serve"]) == 0
    assert started["host"] == "127.0.0.1"


def test_serve_with_demo_reads_no_real_source(tmp_path, monkeypatch):
    def fail(settings):
        raise AssertionError("a demo must not touch the real sources")

    monkeypatch.setattr(cli, "PAGE_FOLDER", tmp_path)
    monkeypatch.setattr(cli, "enabled_sources", fail)
    monkeypatch.setattr(uvicorn, "run", lambda api, **options: None)
    assert cli.main(["--data", str(tmp_path), "serve", "--demo"]) == 0


def test_serve_says_how_to_build_a_missing_page(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "PAGE_FOLDER", tmp_path / "missing")
    assert cli.main(["--data", str(tmp_path), "serve"]) == 1
    assert "npm" in capsys.readouterr().err


def test_the_map_can_be_downloaded_without_the_page(tmp_path, monkeypatch, capsys):
    def download(file, report):
        file.write_text("map")

    monkeypatch.setattr(cli, "download_map", download)
    assert cli.main(["--data", str(tmp_path), "map", "download"]) == 0
    assert (tmp_path / MAP_FILE).read_text() == "map"

    def fail(file, report):
        raise DownloadError("The map provider answered 500.")

    monkeypatch.setattr(cli, "download_map", fail)
    assert cli.main(["--data", str(tmp_path), "map", "download"]) == 1
    assert "answered 500" in capsys.readouterr().err
