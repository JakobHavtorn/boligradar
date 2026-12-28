"""A program that stands in for Claude Code. It notes how it was started, and writes what the test wants."""

import json
import os
import stat
import sys

SCRIPT = """#!{python}
import json, os, sys, time
folder = {folder!r}
plan = json.load(open(os.path.join(folder, "plan.json")))
text = sys.stdin.buffer.read().decode()
json.dump(
    {{"arguments": sys.argv[1:], "input": text, "env": dict(os.environ), "folder": os.listdir(".")}},
    open(os.path.join(folder, "seen.json"), "w"),
)
for line in plan["account" if sys.argv[1:3] == ["auth", "status"] else "lines"]:
    print(line if isinstance(line, str) else json.dumps(line), flush=True)
time.sleep(plan["then_wait"])
"""

SIGNED_IN = {"loggedIn": True, "apiProvider": "firstParty", "email": "ea@example.com"}


class FakeClaude:
    def __init__(self, folder):
        self._folder = folder
        self.program = str(folder / "claude")
        (folder / "claude").write_text(SCRIPT.format(python=sys.executable, folder=str(folder)))
        os.chmod(self.program, stat.S_IRWXU)
        self.says()

    def says(self, *lines, account=SIGNED_IN, then_wait=0):
        plan = {"lines": lines, "account": [account], "then_wait": then_wait}
        (self._folder / "plan.json").write_text(json.dumps(plan))

    @property
    def seen(self):
        return json.loads((self._folder / "seen.json").read_text())


def result(answer=None, **changes):
    entry = {"type": "result", "subtype": "success", "is_error": False, "total_cost_usd": 0.0019}
    return entry | {"structured_output": answer} | changes


def stream(**event):
    return {"type": "stream_event", "event": event}
