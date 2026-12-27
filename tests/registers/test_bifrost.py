import httpx2
import pytest

from boligradar.registers.bifrost import Bifrost, KeyState


class Service:
    """An invented service. A test sets what it answers, the key and the time."""

    def __init__(self, status=200):
        self.status = status
        self.key: str | None = "key"
        self.time = 0.0
        self.asked = 0
        transport = httpx2.MockTransport(self.answer)
        self.bifrost = Bifrost(lambda: self.key, transport, lambda seconds: None, lambda: self.time)

    def answer(self, request):
        self.asked += 1
        if self.status is None:
            raise httpx2.ConnectError("down")
        return httpx2.Response(self.status, json={"matches": []})


@pytest.mark.parametrize(
    ("status", "state"),
    [(200, KeyState.WORKS), (401, KeyState.REFUSED), (500, KeyState.UNKNOWN), (None, KeyState.UNKNOWN)],
)
def test_tries_the_key_to_know_whether_it_works(status, state):
    assert Service(status).bifrost.key_state() is state


def test_asks_at_most_once_an_hour():
    service = Service()
    service.bifrost.key_state()
    service.time = 3500
    service.bifrost.key_state()
    assert service.asked == 1
    service.status, service.time = 401, 3700
    assert service.bifrost.key_state() is KeyState.REFUSED
    assert service.asked == 2


def test_a_renewed_or_a_new_key_counts_at_once():
    service = Service(401)
    service.bifrost.key_state()
    service.status = 200
    assert service.bifrost.key_state() is KeyState.REFUSED
    assert service.bifrost.key_state(try_now=True) is KeyState.WORKS
    service.status, service.key = 401, "other"
    assert service.bifrost.key_state() is KeyState.REFUSED


def test_learns_from_every_question():
    service = Service()
    service.bifrost.key_state()
    service.status = 401
    service.bifrost.ask("/resolve", [])
    assert service.bifrost.key_state() is KeyState.REFUSED
    assert "expired" in service.bifrost.key_problem


def test_without_a_key_nothing_is_sent():
    service = Service()
    service.key = None
    assert service.bifrost.key_state(try_now=True) is KeyState.MISSING
    assert service.asked == 0
