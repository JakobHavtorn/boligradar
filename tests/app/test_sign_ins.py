import pytest

from boligradar.app.reading import sign_ins
from boligradar.app.reading.sign_ins import LocalSignIns
from boligradar.app.storage.settings import ModelSettings
from boligradar.extraction.harness import Fault, HarnessError
from boligradar.extraction.opencode import OpenCode


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A computer with two folders of Claude Code, and one that only looks like it."""
    for name in (".claude", ".claude-own"):
        (tmp_path / name).mkdir()
        (tmp_path / name / ".claude.json").touch()
    (tmp_path / ".claude-notes").mkdir()
    folders = []

    class Claude:
        name = "claude-code"

        def __init__(self, folder):
            folders.append(folder)

    monkeypatch.setattr(sign_ins, "ClaudeCode", Claude)
    monkeypatch.setattr(OpenCode, "providers", lambda _: ["home"])
    return tmp_path, folders


def test_it_finds_each_account_once(home):
    folder, given = home
    own = f"claude-code:{folder / '.claude-own'}"
    assert [one.id for one in LocalSignIns(ModelSettings(), folder).all()] == [
        "claude-code",
        own,
        "opencode:home",
    ]
    # Claude Code finds its usual sign-in only when nobody names the folder.
    assert given == [None, folder / ".claude-own"]
    named = LocalSignIns(ModelSettings(config_folder=str(folder / ".claude-own")), folder)
    assert [one.id for one in named.all()] == [own, "claude-code", "opencode:home"]
    usual = LocalSignIns(ModelSettings(config_folder=str(folder / ".claude")), folder)
    assert usual.usual().id == "claude-code"


def test_the_models_of_the_settings_belong_to_their_program_only(home):
    folder, _ = home
    settings = ModelSettings(harness="opencode", reading="home/a", assistant="home/b")
    found = {one.id: (one.reading, one.assistant) for one in LocalSignIns(settings, folder).all()}
    default = ModelSettings()
    assert found["opencode:home"] == ("home/a", "home/b")
    assert found["claude-code"] == (default.reading, default.assistant)
    assert LocalSignIns(default, folder).of("opencode:home").reading == ""


def test_without_opencode_the_others_stay(home, monkeypatch):
    def missing(_):
        raise HarnessError(Fault.MISSING_PROGRAM, "No opencode.")

    monkeypatch.setattr(OpenCode, "providers", missing)
    assert len(LocalSignIns(ModelSettings(), home[0]).all()) == 2
