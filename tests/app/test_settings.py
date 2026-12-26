from pathlib import Path

from boligradar.app.settings import DATA_FOLDER_VARIABLE, SETTINGS_FILE, data_folder, load_settings


def test_first_start_writes_settings_that_the_user_can_edit(tmp_path):
    folder = tmp_path / "data"
    assert len(load_settings(folder).people) == 2
    (folder / SETTINGS_FILE).write_text('people = ["A", "B", "C"]')
    assert load_settings(folder).people == ["A", "B", "C"]


def test_the_data_folder_can_move(monkeypatch, tmp_path):
    monkeypatch.delenv(DATA_FOLDER_VARIABLE, raising=False)
    repository = Path(__file__).parents[2]
    assert not data_folder().is_relative_to(repository)
    monkeypatch.setenv(DATA_FOLDER_VARIABLE, str(tmp_path / "a"))
    assert data_folder() == tmp_path / "a"
    assert data_folder(tmp_path / "b") == tmp_path / "b"
