import threading

import pytest

from boligradar.app.work import Tasks, Worker


def fail():
    raise ValueError("a secret address")


def test_it_repeats_the_step_until_nothing_is_left():
    left, rests = [3, 2, 1], []
    worker = Worker("tests", lambda: bool(left.pop()) and bool(left), on_rest=lambda: rests.append(1))
    worker.wake()
    worker.wait(5)
    assert (left, rests, worker.is_working) == ([], [1], False)


def test_a_wake_during_the_last_step_is_not_forgotten():
    steps, started, may_end = [], threading.Event(), threading.Event()

    def step():
        steps.append(1)
        started.set()
        may_end.wait(5)
        return False

    worker = Worker("tests", step)
    worker.wake()
    assert started.wait(5)
    worker.wake()
    may_end.set()
    worker.wait(5)
    assert len(steps) == 2


def test_it_rests_already_when_it_says_so():
    seen = []
    worker = Worker("tests", lambda: False, on_rest=lambda: seen.append(worker.is_working))
    worker.wake()
    worker.wait(5)
    assert seen == [False]


@pytest.mark.parametrize("on_fault", [lambda _: None, lambda _: fail()], ids=["heard", "fails too"])
def test_after_a_fault_it_can_work_again(on_fault):
    steps = [fail, lambda: False]
    worker = Worker("tests", lambda: steps.pop(0)(), on_fault=on_fault)
    worker.wake()
    worker.wait(5)
    assert not worker.is_working
    worker.wake()
    worker.wait(5)
    assert steps == []


def test_a_fault_at_rest_does_not_end_a_worker_that_wakes_by_itself():
    third, steps = threading.Event(), []

    def step():
        steps.append(1)
        if len(steps) >= 3:
            third.set()
        return False

    worker = Worker("tests", step, on_rest=fail, every=0.01)
    worker.wake()
    assert third.wait(5)
    worker.close()
    worker.wait(5)
    done = len(steps)
    worker.wake()
    worker.wait(5)
    assert len(steps) == done


def test_a_key_has_one_task_at_a_time_and_is_free_after_a_fault():
    may_end = threading.Event()
    tasks: Tasks[str] = Tasks("tests")
    faults: list[Exception] = []

    def work():
        may_end.wait(5)
        fail()

    task = tasks.claim("a")
    assert task
    task.start(work, faults.append)
    assert tasks.claim("a") is None
    assert tasks.claim("b")
    tasks.stop("a")
    assert task.is_stopped
    may_end.set()
    tasks.wait(5)
    assert tasks.running() == ["b"]
    assert [str(one) for one in faults] == ["a secret address"]
    assert tasks.claim("a")
