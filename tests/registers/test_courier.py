import httpx2
import pytest

from boligradar.registers.base import Unavailable
from boligradar.registers.courier import Courier


def ask(*statuses):
    """The answer to one question, when the service gives these statuses in turn, and how long we waited."""
    replies = iter(statuses)
    waits: list[float] = []

    def answer(request):
        status = next(replies)
        if status is None:
            raise httpx2.ConnectError("no network")
        return httpx2.Response(status)

    courier = Courier("Prøve", "https://map.example", httpx2.MockTransport(answer), waits.append)
    return courier.ask({"a": "b"}), waits


@pytest.mark.parametrize("trouble", [[None], [503], [500, None]])
def test_tries_again_after_a_moment_of_trouble(trouble):
    answer, waits = ask(*trouble, 200)
    assert answer.status_code == 200
    assert waits == [2, 4][: len(trouble)]


def test_gives_up_after_three_tries_and_at_once_when_the_service_refuses():
    assert ask(503, 503, 503) == (Unavailable("Prøve answered 503."), [2, 4])
    assert ask(403) == (Unavailable("Prøve answered 403."), [])
