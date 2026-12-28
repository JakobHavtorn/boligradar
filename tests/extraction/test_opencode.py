import json
import os
import stat
import sys

import pytest

from boligradar.extraction.harness import (
    Account,
    Draft,
    Event,
    Fault,
    HarnessError,
    Picture,
    Question,
    ToolAnswer,
    ToolServer,
    ToolUse,
)
from boligradar.extraction.opencode import OpenCode

SCHEMA = {
    "type": "object",
    "properties": {"rooms": {"type": ["integer", "null"]}},
    "required": ["rooms"],
    "additionalProperties": False,
}
QUESTION = Question("You read a text.", "Fire værelser.", SCHEMA)
SCRIPT = """#!{python}
import json, os, sys
folder = {folder!r}
plan = json.load(open(os.path.join(folder, "plan.json")))
settings = os.path.join(os.environ["XDG_CONFIG_HOME"], "opencode", "opencode.json")
seen = {{"arguments": sys.argv[1:], "input": sys.stdin.read(), "env": dict(os.environ)}}
seen["settings"] = json.load(open(settings))
with open(os.path.join(folder, "seen.jsonl"), "a") as file:
    file.write(json.dumps(seen) + "\\n")
if sys.argv[1] == "auth":
    print(plan["accounts"])
elif sys.argv[1] == "models":
    print("home/small\\nother/large\\nhome/large")
elif sys.argv[1] == "run":
    calls = [json.loads(line)["arguments"][0] for line in open(os.path.join(folder, "seen.jsonl"))]
    turn = calls.count("run")
    for line in plan["turns"][turn - 1]:
        print(json.dumps(line), flush=True)
elif plan["refuses_delete"]:
    print("The database is locked")
    sys.exit(1)
"""


class FakeOpenCode:
    def __init__(self, folder):
        self._folder = folder
        self.program = str(folder / "opencode")
        (folder / "opencode").write_text(SCRIPT.format(python=sys.executable, folder=str(folder)))
        os.chmod(self.program, stat.S_IRWXU)
        self.says()

    def says(self, *turns, accounts="[]", refuses_delete=False):
        plan = {"turns": turns, "accounts": accounts, "refuses_delete": refuses_delete}
        (self._folder / "plan.json").write_text(json.dumps(plan))

    @property
    def seen(self):
        return [json.loads(line) for line in (self._folder / "seen.jsonl").read_text().splitlines()]


@pytest.fixture
def fake(tmp_path):
    return FakeOpenCode(tmp_path)


def text(said, cost=0.001):
    return [
        {"type": "text", "part": {"text": said}},
        {"type": "step_finish", "part": {"reason": "stop", "cost": cost}},
    ]


def ask(fake, question=QUESTION, **more):
    return OpenCode("home", program=fake.program).run(question, "home/small", **more)


def test_it_asks_without_tools_and_without_the_settings_of_the_user(fake, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "secret")
    fake.says(text('Here it is:\n```json\n{"rooms": 4}\n```'))
    reply = ask(fake)
    assert (reply.answer, reply.model, str(reply.cost)) == ({"rooms": 4}, "home/small", "0.001")
    run, delete = fake.seen
    assert {"--standalone", "--title"} <= set(run["arguments"])
    assert run["settings"]["permissions"] == [{"action": "*", "resource": "*", "effect": "deny"}]
    assert run["settings"]["agents"]["boligradar"]["system"] == "You read a text."
    assert "mcp" not in run["settings"]
    assert run["env"]["OPENCODE_DISABLE_CLAUDE_CODE"] == "1"
    assert "OPENAI_API_KEY" not in run["env"]
    assert run["input"].startswith("Fire værelser.")  # not among the arguments, which other programs can see
    assert "Fire" not in str(run["arguments"])
    session = run["arguments"][run["arguments"].index("--session") + 1]
    assert delete["arguments"] == ["session", "delete", session, "--standalone"]


def test_only_our_tools_are_open(fake):
    server = ToolServer("boligradar", ("python", "-m", "tools"), ("home", "costs"))
    used = {
        "type": "tool_use",
        "part": {
            "tool": "boligradar_home",
            "state": {"status": "completed", "input": {"a": 1}, "output": "{}"},
        },
    }
    fake.says([{"type": "text", "part": {"text": "I look it up."}}, used, *text('{"rooms": 4}')])
    events: list[Event] = []
    assert ask(fake, Question("", "", SCHEMA, tools=server), report=events.append).answer == {"rooms": 4}
    settings = fake.seen[0]["settings"]
    assert settings["permissions"] == [
        {"action": "*", "resource": "*", "effect": "deny"},
        {"action": "boligradar_home", "resource": "*", "effect": "allow"},
        {"action": "boligradar_costs", "resource": "*", "effect": "allow"},
    ]
    assert settings["mcp"]["servers"]["boligradar"]["command"] == ["python", "-m", "tools"]
    wanted = [one for one in events if isinstance(one, (ToolUse, ToolAnswer, Draft))]
    assert wanted[1:] == [ToolUse("home", {"a": 1}), ToolAnswer("home", "{}"), Draft('{"rooms": 4}')]


def test_a_wrong_form_is_asked_again_at_most_twice(fake):
    fake.says(text("Four rooms."), text('{"rooms": "four"}'), text('{"rooms": 4}'))
    reply = ask(fake)
    assert (reply.answer, str(reply.cost)) == ({"rooms": 4}, "0.003")
    asked = [one["input"] for one in fake.seen if one["arguments"][0] == "run"]
    assert "it is no JSON object" in asked[1]
    assert "'four' is not of type" in asked[2]
    assert len({one["arguments"][-1] for one in fake.seen}) > 1
    fake.says(*[text("Four.")] * 10)
    with pytest.raises(HarnessError) as raised:
        ask(fake)
    assert raised.value.fault is Fault.BAD_REPLY


def test_the_pictures_travel_as_files(fake):
    fake.says(text('{"rooms": 4}'))
    ask(fake, Question("", "", SCHEMA, (Picture(b"one", "image/jpeg"), Picture(b"two", "image/png"))))
    arguments = fake.seen[0]["arguments"]
    files = [arguments[at + 1] for at, one in enumerate(arguments) if one == "--file"]
    assert [one.rpartition("/")[2] for one in files] == ["picture-1.jpeg", "picture-2.png"]
    assert not any(os.path.exists(one) for one in files)


@pytest.mark.parametrize(
    ("error", "fault"),
    [
        ({"type": "provider.free-limit", "status": 429, "retryAfterMs": 60_000}, Fault.LIMIT_REACHED),
        ({"type": "provider.auth", "status": 401, "message": "ea@example.com"}, Fault.SIGNED_OUT),
        ({"type": "unknown", "message": "ea@example.com"}, Fault.FAILED),
    ],
)
def test_a_fault_is_a_sentence_without_the_words_of_the_provider(fake, error, fault):
    fake.says([{"type": "error", "error": error}])
    with pytest.raises(HarnessError) as raised:
        ask(fake)
    assert raised.value.fault is fault
    assert "ea@" not in str(raised.value)
    assert (raised.value.until is not None) == (fault is Fault.LIMIT_REACHED)
    assert fake.seen[-1]["arguments"][:2] == ["session", "delete"]


def test_a_program_that_just_ends_gave_no_answer(fake):
    fake.says([{"type": "text", "part": {"text": '{"rooms": 4}'}}])
    with pytest.raises(HarnessError) as raised:
        ask(fake)
    assert raised.value.fault is Fault.FAILED


def test_a_session_goes_away_also_when_the_user_stops(fake):
    class Stopped(Exception):
        pass

    def stop(_):
        raise Stopped

    fake.says(text('{"rooms": 4}'))
    with pytest.raises(Stopped):
        ask(fake, report=stop)
    assert fake.seen[-1]["arguments"][:2] == ["session", "delete"]


def test_a_model_of_another_provider_gets_nothing(fake, tmp_path):
    with pytest.raises(HarnessError, match="which you allowed"):
        OpenCode("home", program=fake.program).run(QUESTION, "work/small")
    assert not (tmp_path / "seen.jsonl").exists()


def accounts(**providers):
    """What opencode says about the sign-ins of each provider."""
    return json.dumps(
        [{"id": "int_1", "name": name, "connections": some} for name, some in providers.items()]
    )


def test_with_two_accounts_it_names_the_active_one_or_refuses(fake):
    home, work = {"label": "ea@example.com"}, {"label": "ea@work.example"}
    one = OpenCode("openai", program=fake.program)
    fake.says(accounts=accounts(OpenAI=[home, work]))
    with pytest.raises(HarnessError, match="2 accounts of openai"):
        one.account()
    fake.says(accounts=accounts(OpenAI=[home, work | {"active": True}]))
    assert one.account().name == "ea@work.example"
    fake.says(accounts="no list")
    with pytest.raises(HarnessError, match="cannot read which account"):
        one.account()


def test_a_session_that_stays_is_tried_again_and_named(fake, caplog):
    one = OpenCode("home", program=fake.program)
    fake.says(text('{"rooms": 4}'), text('{"rooms": 4}'), refuses_delete=True)
    assert one.run(QUESTION, "home/small").answer == {"rooms": 4}
    run, first, second = fake.seen
    session = run["arguments"][run["arguments"].index("--session") + 1]
    assert first["arguments"] == second["arguments"] == ["session", "delete", session, "--standalone"]
    assert session in caplog.text
    assert "Fire" not in caplog.text
    fake.says(text('{"rooms": 4}'), text('{"rooms": 4}'))
    one.run(QUESTION, "home/small")
    assert session in fake.seen[4]["arguments"]
    assert len(fake.seen) == 6


def test_it_names_the_account_of_the_provider(fake):
    fake.says(
        accounts=accounts(OpenAI=[{"label": "ea@example.com"}], **{"GitHub Copilot": [{"label": "ea"}]})
    )
    assert OpenCode("openai", program=fake.program).account() == Account("openai", "ea@example.com")
    assert OpenCode("github-copilot", program=fake.program).account() == Account("github-copilot", "ea")
    assert OpenCode("home", program=fake.program).account() == Account("home", "no stored sign-in")


def test_own_providers_travel_and_nothing_else_does(fake, tmp_path, monkeypatch):
    own = tmp_path / "own"
    own.mkdir()
    described = {"home": {"settings": {"baseURL": "http://127.0.0.1:1234/v1", "apiKey": "{env:HOME_KEY}"}}}
    file = own / "opencode.jsonc"
    more = '"mcp": {"x": {}}, /* the user has "tools" */ "permissions": [],}'
    file.write_text(f'{{ // mine\n"providers": {json.dumps(described)}, {more}')
    monkeypatch.setenv("HOME_KEY", "secret")
    monkeypatch.setenv("WORK_KEY", "other")
    fake.says(text('{"rooms": 4}'))
    OpenCode("home", own, fake.program).run(QUESTION, "home/small")
    settings = fake.seen[0]["settings"]
    assert settings["providers"] == described
    assert fake.seen[0]["env"]["HOME_KEY"] == "secret"
    assert "WORK_KEY" not in fake.seen[0]["env"]
    assert "mcp" not in settings
    assert settings["permissions"][0]["effect"] == "deny"
    assert OpenCode("home", own, fake.program).account() == Account(
        "home", "127.0.0.1:1234, described in your settings"
    )
    described["home"]["settings"]["baseURL"] = "https://{env:HOST}/v1"
    file.write_text(json.dumps({"providers": described}))
    monkeypatch.setenv("HOST", "gateway.example")
    assert OpenCode("home", own, fake.program).account().name.startswith("gateway.example,")
    file.write_text("// no JSON")
    with pytest.raises(HarnessError, match="cannot read the providers"):
        OpenCode("home", own, fake.program).run(QUESTION, "home/small")


def test_it_lists_the_providers_that_the_user_chose_and_their_models(fake, tmp_path):
    accounts = [
        {"id": "paid", "name": "Paid", "connections": [{"label": "ea@example.com"}]},
        {"id": "unused", "name": "Unused", "connections": []},
    ]
    fake.says(accounts=json.dumps(accounts))
    own = tmp_path / "own"
    own.mkdir()
    (own / "opencode.json").write_text('{"provider": {"home": {}}}')
    assert OpenCode("", own, fake.program).providers() == ["home", "paid"]
    assert OpenCode("home", own, fake.program).models() == ("home/small", "home/large")
    fake.says(accounts="no JSON")
    with pytest.raises(HarnessError, match="cannot read which account"):
        OpenCode("", own, fake.program).providers()
