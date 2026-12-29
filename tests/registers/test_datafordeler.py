import logging

import httpx2
import pytest
from tests.registers.fake_datafordeler import KEY, FakeDatafordeler, page

from boligradar.registers.base import Found, NotFound, Unavailable
from boligradar.registers.datafordeler import KeyState


def roads(fake, *ids):
    return fake.service.answer(lambda: fake.service.find("DAR_NavngivenVej", "vejnavn", id_lokalId=ids))


@pytest.mark.parametrize(
    ("reply", "state"),
    [
        (httpx2.Response(200, json={}), KeyState.WORKS),
        (httpx2.Response(401), KeyState.REFUSED),
        (httpx2.Response(500), KeyState.UNKNOWN),
        (httpx2.ConnectError("down"), KeyState.UNKNOWN),
    ],
)
def test_tries_the_key_to_know_whether_it_works(reply, state):
    assert FakeDatafordeler(replies=[reply]).service.key_state() is state


def test_asks_at_most_once_an_hour():
    fake = FakeDatafordeler()
    fake.service.key_state()
    fake.time = 3500
    fake.service.key_state()
    assert len(fake.requests) == 1
    fake.time, fake.replies = 3700, [httpx2.Response(401)]
    assert fake.service.key_state() is KeyState.REFUSED


def test_a_renewed_or_a_new_key_counts_at_once():
    fake = FakeDatafordeler(replies=[httpx2.Response(401)])
    assert fake.service.key_state() is KeyState.REFUSED
    assert "expired" in fake.service.key_problem
    assert fake.service.key_state(try_now=True) is KeyState.WORKS
    assert fake.service.key_problem is None
    fake.key, fake.replies = "other", [httpx2.Response(401)]
    assert fake.service.key_state() is KeyState.REFUSED


def test_another_key_can_be_tried_and_changes_nothing():
    fake = FakeDatafordeler()
    fake.service.key_state()
    fake.replies = [httpx2.Response(401)]
    assert fake.service.try_key("other") is KeyState.REFUSED
    assert fake.service.key_state() is KeyState.WORKS


def test_learns_from_every_question():
    fake = FakeDatafordeler()
    fake.service.key_state()
    fake.replies = [httpx2.Response(401)]
    roads(fake, "1")
    assert fake.service.key_state() is KeyState.REFUSED


def test_without_a_key_nothing_is_sent():
    fake = FakeDatafordeler(key=None)
    assert fake.service.key_state(try_now=True) is KeyState.MISSING
    assert "no key" in roads(fake, "1").reason
    assert fake.requests == []


def test_reads_all_pages_of_a_long_list():
    rows = [{"id_lokalId": str(n), "vejnavn": f"Vej {n}"} for n in range(230)]
    fake = FakeDatafordeler({"DAR_NavngivenVej": rows})
    assert roads(fake, *(str(n) for n in range(230)), "0").value == rows
    # The service accepts a hundred values, and a value that comes twice is asked once.
    assert len(fake.requests) == 3
    fake.replies = [page("DAR_NavngivenVej", rows[:2], after="MQ=="), page("DAR_NavngivenVej", rows[2:3])]
    assert roads(fake, "x").value == rows[:3]
    assert 'after: "MQ=="' in fake.questions[-1]


def test_asks_for_a_moment_only_in_registers_with_a_history():
    fake = FakeDatafordeler()
    fake.service.find("DAR_NavngivenVej", "vejnavn", id_lokalId=["1"])
    fake.service.find("VUR_BFEKrydsreference", "BFEnummer", BFEnummer=[5])
    assert [str(one.url.path) for one in fake.requests] == ["/DAR/v3", "/VUR/v2"]
    assert ["virkningstid" in question for question in fake.questions] == [True, False]
    assert "BFEnummer: {in: [5]}" in fake.questions[1]


def test_the_key_never_reaches_a_log_or_a_message(caplog):
    caplog.set_level(logging.DEBUG)
    fake = FakeDatafordeler(replies=[httpx2.ConnectError(f"no way to ?apiKey={KEY}")])
    assert KEY not in roads(fake, "1").reason
    assert roads(fake, "1") == Found([])
    # It is in the link, because the service takes it nowhere else.
    assert fake.requests[-1].url.params["apiKey"] == KEY
    assert KEY not in caplog.text


def test_a_fault_keeps_no_error_with_the_key():
    fake = FakeDatafordeler(replies=[httpx2.ConnectError(KEY)])
    with pytest.raises(Exception, match="did not answer") as caught:
        fake.service.find("DAR_NavngivenVej", "vejnavn", id_lokalId=["1"])
    assert caught.value.__suppress_context__


@pytest.mark.parametrize(
    ("reply", "reason"),
    [
        (httpx2.Response(401), "15 minutes"),
        (httpx2.Response(500), "answered 500"),
        (httpx2.Response(200, text="<html>"), "cannot read"),
        (httpx2.Response(200, json={"data": {"DAR_NavngivenVej": {}}}), "cannot read"),
        (httpx2.Response(200, json={"data": {}, "errors": [{"message": "?"}]}), "could not answer"),
    ],
)
def test_a_fault_is_never_an_empty_answer(reply, reason):
    answer = roads(FakeDatafordeler(replies=[reply]), "1")
    assert isinstance(answer, Unavailable)
    assert reason in answer.reason


def test_waits_for_a_busy_service_but_not_for_ever():
    fake = FakeDatafordeler(replies=[httpx2.Response(503)])
    assert isinstance(roads(fake, "1"), Found)
    assert fake.pauses == [2]
    fake = FakeDatafordeler(replies=[httpx2.Response(429)] * 3)
    assert isinstance(roads(fake, "1"), Unavailable)
    assert fake.pauses == [2, 4]


def test_nothing_is_not_a_fault():
    assert FakeDatafordeler().service.answer(lambda: None) == NotFound()
