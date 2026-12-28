import sys
import time

import pytest

from boligradar.extraction.harness import Fault, HarnessError
from boligradar.extraction.program import environment, lines_of

CHILD = "import time; print('ready', flush=True); time.sleep(30); print('late', flush=True)"
WRAPPER = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {CHILD!r}])"


def run(folder, timeout):
    return lines_of([sys.executable, "-c", WRAPPER], "", folder, environment(), timeout)


def test_the_time_limit_holds_for_what_a_wrapper_starts(tmp_path):
    started = time.monotonic()
    with pytest.raises(HarnessError) as raised:
        list(run(tmp_path, timeout=1))
    assert raised.value.fault is Fault.TIME_UP
    assert time.monotonic() - started < 10


def test_a_reader_that_stops_ends_what_a_wrapper_starts(tmp_path):
    lines = run(tmp_path, timeout=60)
    assert "ready\n" in lines
    started = time.monotonic()
    del lines
    assert time.monotonic() - started < 10
