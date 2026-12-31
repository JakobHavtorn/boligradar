import httpx2
import pytest
from tests.registers.map_answers import SITE

from boligradar.app.collecting.look_up import site_checks
from boligradar.app.storage.settings import Settings
from boligradar.model import HomeType, Surroundings
from boligradar.registers.base import Unavailable
from boligradar.registers.datafordeler import Datafordeler


def test_each_register_is_asked_about_the_types_that_it_knows():
    checks = site_checks(Settings(), Datafordeler(lambda: "invented-key"))
    not_asked = {
        one.kind: set(HomeType) - one.home_types for one in checks if one.home_types != set(HomeType)
    }
    assert not_asked == {
        "property": {HomeType.COOPERATIVE_HOME},
        "valuation": {HomeType.COOPERATIVE_HOME},
        "buildings": {HomeType.PLOT},
        "price_index": {HomeType.COOPERATIVE_HOME, HomeType.PLOT},
    }


@pytest.fixture
def broken_network(monkeypatch):
    """Every request of every register gets this reply. A pause takes no time."""

    def use(reply):
        def answer(request):
            if isinstance(reply, Exception):
                raise reply
            return reply

        class Client(httpx2.Client):
            def __init__(self, **options):
                super().__init__(**{**options, "transport": httpx2.MockTransport(answer)})

        monkeypatch.setattr(httpx2, "Client", Client)
        monkeypatch.setattr("time.sleep", lambda _: None)

    return use


@pytest.mark.parametrize(
    "reply",
    [
        httpx2.ConnectError("no network"),
        httpx2.Response(503),
        httpx2.Response(403),
        httpx2.Response(200, text="<html>We are busy</html>"),
        httpx2.Response(200, json={}),
    ],
    ids=["no network", "503", "403", "another page", "empty"],
)
def test_no_register_takes_a_fault_for_an_answer(broken_network, reply):
    """Else a home would show "no risk", while nobody has checked it."""
    broken_network(reply)
    checks = site_checks(Settings(), Datafordeler(lambda: "invented-key", sleep=lambda _: None))
    assert {check.kind for check in checks} == set(Surroundings.model_fields)
    answers = {check.kind: check.register.lookup([SITE])[0] for check in checks}
    assert {kind for kind, answer in answers.items() if not isinstance(answer, Unavailable)} == set()
