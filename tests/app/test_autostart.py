import plistlib
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from boligradar.app.autostart import Autostart, AutostartError, Start, StartGuard, State, start_for

START = Start(("/venv/bin/python", "-m", "boligradar.app.cli", "--data", "/data/100% mine", "serve"), "/a:/b")


class System:
    """Records the commands, and fails those that start with a word of `fails`."""

    def __init__(self, *fails: str) -> None:
        self.commands: list[list[str]] = []
        self._fails = fails

    def __call__(self, command):
        self.commands.append(list(command))
        return 1 if any(word in command for word in self._fails) else 0


def test_it_works_only_where_the_system_can_start_it(tmp_path):
    with pytest.raises(AutostartError):
        Autostart(tmp_path, "win32")


def test_on_macos_a_launch_agent_of_the_user_starts_serve_with_the_path_of_now(tmp_path):
    system = System()
    start = Autostart(tmp_path, "darwin", system, uid=lambda: 501)
    assert start.state() is State.OFF
    start.on(START)
    agent = plistlib.loads(start.file.read_bytes())
    assert start.file == tmp_path / "Library/LaunchAgents/local.boligradar.plist"
    assert agent["ProgramArguments"] == list(START.arguments)
    assert agent["EnvironmentVariables"] == {"PATH": "/a:/b"}
    assert (agent["RunAtLoad"], agent["KeepAlive"]) == (True, {"SuccessfulExit": False})
    assert ["launchctl", "bootstrap", "gui/501", str(start.file)] in system.commands
    assert start.state() is State.ON
    assert start.off()
    assert not start.file.exists()
    assert system.commands[-1] == ["launchctl", "bootout", "gui/501/local.boligradar"]
    assert not start.off()


def test_on_linux_a_service_of_the_user_restarts_after_a_crash_but_not_in_a_loop(tmp_path):
    system = System()
    start = Autostart(tmp_path, "linux", system)
    start.on(START)
    unit = start.file.read_text()
    assert start.file == tmp_path / ".config/systemd/user/boligradar.service"
    command = '"/venv/bin/python" "-m" "boligradar.app.cli" "--data" "/data/100%% mine" "serve"'
    assert f"ExecStart={command}" in unit
    assert 'Environment="PATH=/a:/b"' in unit
    assert "Restart=on-failure" in unit
    assert "StartLimitBurst=5" in unit
    assert ["systemctl", "--user", "enable", "--now", "boligradar.service"] in system.commands
    start.off()
    assert not start.file.exists()
    assert ["systemctl", "--user", "disable", "--now", "boligradar.service"] in system.commands


def test_a_system_that_refuses_leaves_nothing_behind(tmp_path):
    start = Autostart(tmp_path, "linux", System("enable"))
    with pytest.raises(AutostartError, match="systemctl --user enable"):
        start.on(START)
    assert not start.file.exists()


def test_the_state_says_when_the_system_has_not_loaded_it(tmp_path):
    start = Autostart(tmp_path, "darwin", System("print"), uid=lambda: 501)
    start.on(START)
    assert start.state() is State.ON_NOT_LOADED


def test_the_start_uses_the_data_folder_and_finds_the_usual_places_of_the_programs(tmp_path):
    start = start_for(tmp_path, 8800, "/usr/bin:/bin", Path("/Users/ea"))
    assert start.arguments[-6:] == (
        "--data",
        str(tmp_path.resolve()),
        "serve",
        "--port",
        "8800",
        "--autostarted",
    )
    places = start.path.split(":")
    assert places[:2] == ["/usr/bin", "/bin"]
    assert "/Users/ea/.local/bin" in places
    assert "/opt/homebrew/bin" in places


def test_missing_programs_are_named(tmp_path):
    (tmp_path / "uv").write_text("")
    (tmp_path / "uv").chmod(0o755)
    assert Start(("serve",), str(tmp_path)).missing == ["claude", "opencode"]


def test_the_guard_stops_after_five_starts_in_ten_minutes(tmp_path):
    guard, at = StartGuard(tmp_path / "logs" / "starts.json"), datetime(2026, 12, 30, tzinfo=UTC)
    assert all(guard.allows(at + timedelta(minutes=one)) for one in range(5))
    assert not guard.allows(at + timedelta(minutes=5))
    assert guard.allows(at + timedelta(hours=1))  # a crash an hour later starts again
