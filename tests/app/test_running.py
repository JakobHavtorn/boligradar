import _socket
import contextlib
import json
import logging
import socket
import sys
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


def test_a_program_that_is_no_web_server_is_another_one():
    with socket.create_server(("127.0.0.1", 0)) as server:

        def greet():
            while True:
                try:
                    caller, _ = server.accept()
                except OSError:
                    return
                # The one who asked can hang up first.
                with caller, contextlib.suppress(OSError):
                    caller.sendall(b"SSH-2.0-invented\r\n")
                    caller.recv(1_000)

        threading.Thread(target=greet, daemon=True).start()
        assert owner_of(server.getsockname()[1]) is Owner.OTHER


def test_a_free_port_has_nobody():
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    assert owner_of(port) is Owner.NOBODY


def test_the_log_has_the_crash_of_a_thread_and_faults_of_the_server_without_their_values(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)

    def fail():
        try:
            raise KeyError("Prøvevej 1")
        except KeyError as error:
            raise ValueError("Prøvevej 2") from error

    log_to(tmp_path / "boligradar.log")
    thread = threading.Thread(target=fail, name="collector")
    thread.start()
    thread.join()
    logging.getLogger("uvicorn.error").error("Exception in ASGI application")
    logging.basicConfig(force=True, handlers=[logging.NullHandler()])
    log = (tmp_path / "boligradar.log").read_text()
    for part in ("The thread collector stopped", "in fail", "ValueError", "KeyError", "ASGI"):
        assert part in log
    assert "Prøvevej" not in log.replace('raise KeyError("Prøvevej 1")', "").replace(
        'raise ValueError("Prøvevej 2")', ""
    )


def test_the_log_has_a_limited_size(tmp_path):
    log_to(tmp_path / "logs" / "boligradar.log")
    for _ in range(3_000):
        logging.getLogger("boligradar").error("x" * 1_000)
    files = sorted(path.name for path in (tmp_path / "logs").iterdir())
    assert files == ["boligradar.log", "boligradar.log.1"]
    assert all(path.stat().st_size <= 1_001_000 for path in (tmp_path / "logs").iterdir())
    logging.basicConfig(force=True, handlers=[logging.NullHandler()])
