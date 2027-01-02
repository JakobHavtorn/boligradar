import httpx2

from boligradar.registers.base import USER_AGENT
from boligradar.registers.datafordeler import KeyState
from boligradar.registers.dataforsyningen import CHECK_SERVICE, ORTOFOTO, Dataforsyningen


def client(*replies, token="a-token", clock=None):
    """A client that gives these replies in turn, with the questions that it asked."""
    waiting = list(replies)
    asked: list[httpx2.Request] = []
    times: list[float] = [0]

    def answer(request):
        asked.append(request)
        reply = waiting.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    made = Dataforsyningen(
        lambda: token, httpx2.MockTransport(answer), clock=(lambda: times[0]) if clock is None else clock
    )
    return made, asked


def capabilities(*status):
    return httpx2.Response(status[0] if status else 200, text="<Capabilities/>")


def test_the_token_travels_in_a_header_and_never_in_a_link():
    service, asked = client(capabilities())
    assert service.key_state(try_now=True) is KeyState.WORKS
    (question,) = asked
    assert question.headers["token"] == "a-token"
    assert question.url.params["service"] == "WMS"
    assert str(question.url).startswith(CHECK_SERVICE)
    assert "token" not in question.url.params
    assert question.headers["User-Agent"] == USER_AGENT


def test_the_check_asks_an_open_service_and_the_tiles_the_aerial_one():
    """The orthophoto service can be closed while the token is fine, so the card asks another."""
    service, asked = client(capabilities(), httpx2.Response(200, content=b"a photo"))
    assert service.key_state(try_now=True) is KeyState.WORKS
    assert service.tile(10, 674, 1110) is not None
    assert str(asked[0].url).startswith(CHECK_SERVICE)
    assert str(asked[1].url).startswith(ORTOFOTO)


def test_without_a_token_nothing_is_asked():
    service, asked = client(capabilities(), token=None)
    assert service.key_state(try_now=True) is KeyState.MISSING
    assert asked == []


def test_the_service_can_refuse_a_token():
    service, _ = client(httpx2.Response(401))
    assert service.key_state(try_now=True) is KeyState.REFUSED


def test_a_service_that_does_not_answer_leaves_the_key_unknown():
    service, _ = client(httpx2.ConnectError("down"))
    assert service.key_state(try_now=True) is KeyState.UNKNOWN


def test_the_state_is_asked_at_most_once_an_hour():
    waiting: list[httpx2.Response] = [capabilities(), capabilities()]
    times = [0.0]
    asked: list[httpx2.Request] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        asked.append(request)
        return waiting.pop(0)

    service = Dataforsyningen(lambda: "a-token", httpx2.MockTransport(answer), clock=lambda: times[0])
    assert service.key_state() is KeyState.WORKS
    times[0] = 1000
    assert service.key_state() is KeyState.WORKS
    assert len(asked) == 1
    times[0] = 3601
    assert service.key_state() is KeyState.WORKS
    assert len(asked) == 2


def test_another_key_is_tried_without_being_used():
    service, asked = client(capabilities())
    assert service.try_key("another-one") is KeyState.WORKS
    assert asked[0].headers["token"] == "another-one"


def test_a_tile_is_asked_about_the_right_level_row_and_column():
    service, asked = client(httpx2.Response(200, content=b"a photo"))
    reply = service.tile(10, 674, 1110)
    assert reply is not None
    assert reply.content == b"a photo"
    question = dict(asked[0].url.params)
    assert question["layer"] == "orto_foraar"
    assert question["tilematrixset"] == "View1"
    assert question["tilematrix"] == "L10"
    assert question["tilerow"] == "674"
    assert question["tilecol"] == "1110"
    assert question["format"] == "image/jpeg"


def test_a_tile_that_the_service_does_not_give_is_no_tile():
    service, _ = client(httpx2.Response(401))
    assert service.tile(10, 674, 1110) is None
