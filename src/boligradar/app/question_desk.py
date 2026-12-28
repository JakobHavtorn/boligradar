"""Answers the questions of the user about a home, in the background."""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel

from boligradar.app.home_store import now
from boligradar.app.home_tools import named_texts
from boligradar.app.model_desk import ModelDesk, ModelOff, Purpose, Versions
from boligradar.extraction.answering import (
    PROMPT_VERSION,
    SCHEMA_VERSION,
    Evidence,
    Part,
    question_about,
    read_answer,
    read_draft,
)
from boligradar.extraction.harness import Draft, Event, HarnessError, ToolAnswer, ToolServer, ToolUse
from boligradar.extraction.numbers import values_in
from boligradar.model import Home

_VERSIONS = Versions(PROMPT_VERSION, SCHEMA_VERSION)
_TIMEOUT = 300
# The numbers in a listing text count only through a quote, because the reader can then see where they stand.
_TEXTS = "listing_texts"


class State(StrEnum):
    ANSWERING = "answering"
    DONE = "done"
    STOPPED = "stopped"
    FAILED = "failed"


class Exchange(BaseModel):
    """A question and its answer, as far as it is there."""

    question: str
    at: datetime
    is_private_open: bool
    state: State = State.ANSWERING
    problem: str | None = None
    looked_up: list[str] = []  # the tools, in the order of their first use
    parts: list[Part] = []
    question_for_agent: str | None = None
    model: str | None = None


class Busy(Exception):
    def __init__(self) -> None:
        super().__init__("The model still answers your last question about this home.")


class _Stopped(Exception):
    """The user stopped the answer."""


type _Key = tuple[int, int]  # the search and the home

# Starts the tools for a home, by its id and that of the search, and whether private data is open.
type ToolsFor = Callable[[int, int, bool], ToolServer]


class QuestionDesk:
    def __init__(self, model: ModelDesk, tools_for: ToolsFor, clock: Callable[[], datetime] = now) -> None:
        self._model = model
        self._tools_for = tools_for
        self._clock = clock
        self._lock = threading.Lock()
        self._latest: dict[_Key, Exchange] = {}
        self._stops: dict[_Key, threading.Event] = {}  # one for each answer that is being written
        self._threads: list[threading.Thread] = []

    def ask(self, home: Home, search_id: int, text: str, *, is_private_open: bool) -> None:
        """Raises Busy, and ModelOff or HarnessError when no model can be asked."""
        if not self._model.is_on():
            raise ModelOff
        key, stop = (search_id, home.id), threading.Event()
        exchange = Exchange(question=text, at=self._clock(), is_private_open=is_private_open)
        with self._lock:
            if key in self._stops:
                raise Busy
            self._stops[key], self._latest[key] = stop, exchange
            thread = threading.Thread(
                target=self._answer, args=(key, home, exchange, stop), name="question", daemon=True
            )
            self._threads = [*(one for one in self._threads if one.is_alive()), thread]
            thread.start()

    def latest(self, search_id: int, home_id: int) -> Exchange | None:
        with self._lock:
            found = self._latest.get((search_id, home_id))
            return found and found.model_copy(deep=True)

    def stop(self, search_id: int, home_id: int) -> None:
        with self._lock:
            if stop := self._stops.get((search_id, home_id)):
                stop.set()

    def wait(self, seconds: float) -> None:
        """Until all questions have an answer. For tests."""
        for thread in self._threads:
            thread.join(seconds)

    def _answer(self, key: _Key, home: Home, exchange: Exchange, stop: threading.Event) -> None:
        texts = named_texts(home)
        tools: set[str] = set()
        values: set[Decimal] = set()
        drafted = 0  # parts of the draft that the page has

        def evidence() -> Evidence:
            return Evidence(exchange.question, texts, tools, values)

        def report(event: Event) -> None:
            nonlocal drafted
            if stop.is_set():
                raise _Stopped
            match event:
                case ToolUse(tool, _):
                    if tool not in exchange.looked_up:
                        self._change(exchange, looked_up=[*exchange.looked_up, tool])
                case ToolAnswer(tool, text):
                    tools.add(tool)
                    if tool != _TEXTS:
                        values.update(_values(text))
                case Draft(text):
                    parts = read_draft(text, evidence())
                    if len(parts) != drafted:
                        drafted = len(parts)
                        self._change(exchange, parts=parts)

        try:
            command = self._tools_for(home.id, key[0], exchange.is_private_open)
            question = question_about(exchange.question, command, exchange.at.date())
            reply = self._model.ask(Purpose.ASSISTANT, question, _VERSIONS, _TIMEOUT, report)
            parts, for_agent = read_answer(reply.answer, evidence())
            self._change(
                exchange, parts=parts, question_for_agent=for_agent, model=reply.model, state=State.DONE
            )
        except _Stopped:
            self._change(exchange, state=State.STOPPED)
        except (ModelOff, HarnessError) as error:
            self._change(exchange, state=State.FAILED, problem=str(error))
        except Exception as error:
            # Without this, the page would show an answer that never ends.
            logging.getLogger(__name__).exception("cannot answer a question")
            problem = f"The question got no answer because of a fault: {type(error).__name__}"
            self._change(exchange, state=State.FAILED, problem=problem)
        finally:
            with self._lock:
                del self._stops[key]

    def _change(self, exchange: Exchange, **changes: object) -> None:
        with self._lock:
            for name, value in changes.items():
                setattr(exchange, name, value)


def _values(text: str) -> set[Decimal]:
    try:
        return set(values_in(json.loads(text)))
    except ValueError:
        return set(values_in(text))
