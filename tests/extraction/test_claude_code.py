import json
import subprocess

import pytest
from tests.extraction.fake_claude import FakeClaude, result, stream

from boligradar.extraction.claude_code import ClaudeCode
from boligradar.extraction.harness import (
    Account,
    Draft,
    Effort,
    Event,
    Fault,
    HarnessError,
    Picture,
    Question,
    StillWorking,
    ToolAnswer,
    ToolServer,
    ToolUse,
)

SCHEMA = {"type": "object", "properties": {"rooms": {"type": "integer"}}}
QUESTION = Question("Read the listing.", "Prøvevej 1 har 3 værelser.", SCHEMA)


@pytest.fixture
def claude(tmp_path):
    return FakeClaude(tmp_path)


def option(arguments, name):
    return arguments[arguments.index(name) + 1]


def test_it_runs_without_tools_instructions_and_a_stored_session(claude, monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "of-the-shell")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "/of/the/shell")
    claude.says(result({"rooms": 3}))
    reply = ClaudeCode(tmp_path / "mine", claude.program).run(QUESTION, "small")
    assert (reply.answer, reply.model, str(reply.cost)) == ({"rooms": 3}, "small", "0.0019")
    arguments = claude.seen["arguments"]
    assert {"--restricted", "--strict-mcp-config", "--no-session-persistence"} <= set(arguments)
    assert option(arguments, "--tools") == option(arguments, "--setting-sources") == ""
    assert option(arguments, "--system-prompt") == "Read the listing."
    assert json.loads(option(arguments, "--json-schema")) == SCHEMA
    assert "--mcp-config" not in arguments
    assert "--effort" not in arguments  # The model decides, unless the question says otherwise.
    # The text goes through standard input, because other programs can see a command line.
    assert not any("Prøvevej" in argument for argument in arguments)
    assert "Prøvevej 1 har 3 værelser." in claude.seen["input"]
    # The shell does not decide who gets the data, and the folder has no instructions.
    assert "ANTHROPIC_API_KEY" not in claude.seen["env"]
    assert claude.seen["env"]["CLAUDE_CONFIG_DIR"] == str(tmp_path / "mine")
    assert claude.seen["folder"] == []


def test_a_question_can_ask_the_model_to_reason_longer(claude, tmp_path):
    claude.says(result({"rooms": 3}))
    question = Question("Read the listing.", "Prøvevej 1 har 3 værelser.", SCHEMA, effort=Effort.HIGH)
    ClaudeCode(tmp_path / "mine", claude.program).run(question, "small")
    assert option(claude.seen["arguments"], "--effort") == "high"


def test_it_gets_pictures_and_only_our_own_tools(claude):
    claude.says(result({}))
    question = Question(
        "s", "p", SCHEMA, (Picture(b"x", "image/png"),), ToolServer("home", ("run", "me"), ("cost",))
    )
    ClaudeCode(program=claude.program).run(question, "small")
    arguments = claude.seen["arguments"]
    assert option(arguments, "--allowedTools") == "mcp__home__cost"
    servers = json.loads(option(arguments, "--mcp-config"))
    assert servers == {"mcpServers": {"home": {"command": "run", "args": ["me"]}}}
    [_, _name, picture] = json.loads(claude.seen["input"])["message"]["content"]
    assert picture["source"] == {"type": "base64", "media_type": "image/png", "data": "eA=="}


def test_it_reports_the_tools_and_the_answer_so_far(claude):
    def block(name):
        return stream(type="content_block_start", content_block={"type": "tool_use", "name": name})

    def part(text):
        return stream(type="content_block_delta", delta={"type": "input_json_delta", "partial_json": text})

    def answered(call, content, is_error=False):
        block = {"type": "tool_result", "tool_use_id": call, "content": content, "is_error": is_error}
        return {"type": "user", "message": {"content": [block]}}

    used = {"type": "tool_use", "id": "1", "name": "mcp__home__cost", "input": {"cash": 5}}
    claude.says(
        block("mcp__home__cost"),
        part('{"cash": 5}'),
        {"type": "assistant", "message": {"content": [used]}},
        answered("1", [{"type": "text", "text": "7 kr."}]),
        answered("1", "no", is_error=True),
        answered("another call", "8 kr."),
        block("StructuredOutput"),
        part('{"ro'),
        part('oms": 3}'),
        result({"rooms": 3}),
    )
    events: list[Event] = []
    ClaudeCode(program=claude.program).run(QUESTION, "small", report=events.append)
    assert [event for event in events if event != StillWorking()] == [
        ToolUse("cost", {"cash": 5}),
        ToolAnswer("cost", "7 kr."),
        Draft('{"ro'),
        Draft('{"rooms": 3}'),
    ]


REJECTED = {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": 1798440600}}


@pytest.mark.parametrize(
    ("lines", "fault"),
    [
        ([REJECTED, result(is_error=True, result="Sorry")], Fault.LIMIT_REACHED),
        ([result(is_error=True, result="Claude usage limit reached")], Fault.LIMIT_REACHED),
        ([result(is_error=True, result="Please run /login")], Fault.SIGNED_OUT),
        ([result(is_error=True, result="Something else")], Fault.FAILED),
        ([result(None)], Fault.BAD_REPLY),
        (["Not logged in"], Fault.SIGNED_OUT),
        ([], Fault.FAILED),
    ],
)
def test_each_fault_has_its_own_reason(claude, lines, fault):
    claude.says(*lines)
    with pytest.raises(HarnessError) as raised:
        ClaudeCode(program=claude.program).run(QUESTION, "small")
    assert raised.value.fault is fault
    assert (raised.value.until is not None) == (REJECTED in lines)


def test_a_missing_program_and_a_slow_one(claude):
    with pytest.raises(HarnessError) as raised:
        ClaudeCode(program="/no/such/claude").run(QUESTION, "small")
    assert raised.value.fault is Fault.MISSING_PROGRAM
    claude.says(then_wait=30)
    with pytest.raises(HarnessError) as raised:
        ClaudeCode(program=claude.program).run(QUESTION, "small", timeout=0.5)
    assert raised.value.fault is Fault.TIME_UP


def test_a_report_can_stop_it(claude, monkeypatch):
    class Stopped(Exception):
        pass

    def stop(_):
        raise Stopped

    claude.says(then_wait=30)
    started = []
    start = subprocess.Popen

    def note(*given, **more):
        started.append(start(*given, **more))
        return started[-1]

    monkeypatch.setattr(subprocess, "Popen", note)
    # `stopped` holds the frames of the call, so only an explicit end stops the program.
    with pytest.raises(Stopped) as stopped:
        ClaudeCode(program=claude.program).run(QUESTION, "small", report=stop)
    assert stopped.value
    assert started[0].poll() is not None


def test_it_names_the_account(claude):
    assert ClaudeCode(program=claude.program).account() == Account("Anthropic", "ea@example.com")
    claude.says(account={"loggedIn": False})
    with pytest.raises(HarnessError) as raised:
        ClaudeCode(program=claude.program).account()
    assert raised.value.fault is Fault.SIGNED_OUT
