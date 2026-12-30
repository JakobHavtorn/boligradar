import _socket
import json
import logging
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from boligradar.app.running import Owner, log_to, owner_of


@pytest.fixture(autouse=True)
def this_computer_only(monkeypatch, no_real_source):
    """These tests talk to a server on this computer, and to no other."""

    def only_here(host, *rest, **named):
        if host != "127.0.0.1":
            raise RuntimeError(f"a test asked for {host}")
        return _socket.getaddrinfo(host, *rest, **named)

    monkeypatch.setattr(socket, "getaddrinfo", only_here)


def _serve(answer: bytes) -> HTTPServer:
    class Answer(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(answer)

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Answer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.mark.parametrize(
    ("answer", "owner"),
    [(json.dumps({"name": "Boligradar"}).encode(), Owner.BOLIGRADAR), (b"<html>other</html>", Owner.OTHER)],
)
def test_a_start_knows_who_has_the_port(answer, owner):
    server = _serve(answer)
    try:
        assert owner_of(server.server_port) is owner
    finally:
        server.shutdown()
        server.server_close()


def test_a_free_port_has_nobody():
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    assert owner_of(port) is Owner.NOBODY


def test_the_log_has_a_limited_size(tmp_path):
    log_to(tmp_path / "logs" / "boligradar.log")
    for _ in range(3_000):
        logging.getLogger("boligradar").error("x" * 1_000)
    files = sorted(path.name for path in (tmp_path / "logs").iterdir())
    assert files == ["boligradar.log", "boligradar.log.1"]
    assert all(path.stat().st_size <= 1_001_000 for path in (tmp_path / "logs").iterdir())
    logging.basicConfig(force=True, handlers=[logging.NullHandler()])
