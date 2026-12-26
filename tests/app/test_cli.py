import uvicorn

from boligradar.app import cli
from boligradar.app.database import Database
from boligradar.app.settings import DATABASE_FILE


def test_demo_fills_the_database(tmp_path, capsys):
    assert cli.main(["--data", str(tmp_path), "demo", "--count", "5"]) == 0
    assert len(Database(tmp_path / DATABASE_FILE).homes()) == 5


def test_serve_listens_on_localhost_only(tmp_path, monkeypatch):
    started = {}
    monkeypatch.setattr(cli, "PAGE_FOLDER", tmp_path)
    monkeypatch.setattr(uvicorn, "run", lambda api, **options: started.update(options))
    assert cli.main(["--data", str(tmp_path), "serve"]) == 0
    assert started["host"] == "127.0.0.1"


def test_serve_says_how_to_build_a_missing_page(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "PAGE_FOLDER", tmp_path / "missing")
    assert cli.main(["--data", str(tmp_path), "serve"]) == 1
    assert "npm" in capsys.readouterr().err
