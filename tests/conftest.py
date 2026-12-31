import os
import socket

import pytest

from boligradar.app.storage.database import Database


@pytest.fixture
def database(tmp_path):
    return Database(tmp_path / "test.sqlite3")


@pytest.fixture(autouse=True)
def no_real_source(monkeypatch):
    """A test that forgets its invented source fails, and does not call the real one."""
    if any(name.startswith("BOLIGRADAR_LIVE") for name in os.environ):
        return

    def refuse(host, *_, **__):
        raise RuntimeError(f"a test asked for {host}")

    monkeypatch.setattr(socket, "getaddrinfo", refuse)
