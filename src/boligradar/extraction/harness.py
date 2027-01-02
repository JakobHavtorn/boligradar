"""The one interface to a language model. Each harness is a program that runs one."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, NamedTuple, Protocol

from boligradar.model import unkeyed

type Json = dict[str, Any]


class Fault(StrEnum):
    MISSING_PROGRAM = "missing_program"
    SIGNED_OUT = "signed_out"
    LIMIT_REACHED = "limit_reached"  # of the subscription
    BAD_REPLY = "bad_reply"  # it does not fit the schema, or we may not keep it
    TIME_UP = "time_up"
    FAILED = "failed"


class HarnessError(Exception):
    """There is no answer. `why` is a sentence for the user, and holds the English text."""

    def __init__(self, fault: Fault, text: str, until: datetime | None = None) -> None:
        super().__init__(text)
        self.why = unkeyed(text)
        self.fault = fault
        self.until = until  # when a limit ends, if we know it


class Effort(StrEnum):
    """How long the model may reason before it answers. The harness keeps what it reasons."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Account(NamedTuple):
    """Who gets the data."""

    provider: str
    name: str  # often an email address


class Picture(NamedTuple):
    data: bytes
    media_type: str


@dataclass(frozen=True)
class ToolServer:
    """A program of ours that gives the model tools, by the protocol MCP on its standard input and output."""

    name: str
    command: tuple[str, ...]
    tools: tuple[str, ...]


@dataclass(frozen=True)
class Question:
    system: str
    prompt: str
    schema: Json  # of the answer
    pictures: tuple[Picture, ...] = ()
    tools: ToolServer | None = None
    effort: Effort | None = None  # None leaves it to the harness and the model


class Reply(NamedTuple):
    answer: Json
    model: str
    seconds: float
    cost: Decimal | None  # in dollars, at list price


class ToolUse(NamedTuple):
    """The model looks something up."""

    tool: str
    arguments: Json


class ToolAnswer(NamedTuple):
    """What a tool answered."""

    tool: str
    text: str


class Draft(NamedTuple):
    """The answer so far, which is the start of a JSON text."""

    text: str


class StillWorking(NamedTuple):
    """Nothing new. It comes several times a second, so that a report can stop the run."""


type Event = ToolUse | ToolAnswer | Draft | StillWorking
type Report = Callable[[Event], None]


def ignore(_: Event) -> None:
    pass


class Harness(Protocol):
    name: str

    def account(self) -> Account:
        """Ask the program which account it uses. Raises HarnessError."""
        ...

    def models(self) -> tuple[str, ...]:
        """The models that the user can choose. Raises HarnessError."""
        ...

    def run(self, question: Question, model: str, timeout: float = 120, report: Report = ignore) -> Reply:
        """Raises HarnessError, and what `report` raises. Both stop the program."""
        ...
