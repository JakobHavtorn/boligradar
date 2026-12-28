"""Answers the questions of the user about a home, in the background."""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable, Iterable
from datetime import datetime
from decimal import Decimal

from boligradar.app.exchange_store import Exchange, ExchangeStore, LookUp, State
from boligradar.app.home_store import now
from boligradar.app.home_tools import named_texts
from boligradar.app.model_desk import ModelDesk, ModelOff, Purpose, Versions
from boligradar.app.own_question_store import OwnQuestionStore
from boligradar.extraction.answering import (
    PROMPT_VERSION,
    SCHEMA_VERSION,
    Earlier,
    Evidence,
    question_about,
    read_answer,
    read_draft,
)
from boligradar.extraction.harness import Draft, Event, HarnessError, ToolAnswer, ToolServer, ToolUse
from boligradar.extraction.numbers import values_in
from boligradar.facts import facts_for
from boligradar.model import Home

_VERSIONS = Versions(PROMPT_VERSION, SCHEMA_VERSION)
_TIMEOUT = 300
_MOST_EARLIER = 10  # exchanges that go to the model again
# The numbers in a listing text count only through a quote, because the reader can then see where they stand.
_TEXTS = "listing_texts"


class Busy(Exception):
    def __init__(self) -> None:
        super().__init__("The model still answers your last question about this home.")


class _Stopped(Exception):
    """The user stopped the answer."""


type _Key = tuple[int, int]  # the search and the home

# Both take the id of the home, that of the search, and whether private data is open.
type ToolsFor = Callable[[int, int, bool], ToolServer]  # the command that starts the tools
type Fingerprint = Callable[[int, int, bool, Iterable[LookUp]], str]  # of what the tools say now


class QuestionDesk:
    def __init__(
        self,
        exchanges: ExchangeStore,
        questions: OwnQuestionStore,
        model: ModelDesk,
        tools_for: ToolsFor,
        fingerprint: Fingerprint,
        clock: Callable[[], datetime] = now,
    ) -> None:
        self._exchanges = exchanges
        self._questions = questions
        self._model = model
        self._tools_for = tools_for
        self._fingerprint = fingerprint
        self._clock = clock
        self._lock = threading.Lock()
        # The last question of each home, until its answer is stored. One that failed is never stored.
        self._current: dict[_Key, Exchange] = {}
        self._stops: dict[_Key, threading.Event] = {}  # one for each answer that is being written
        self._threads: list[threading.Thread] = []

    def ask(self, home: Home, search_id: int, text: str, *, is_private_open: bool) -> None:
        """Raises Busy, and ModelOff or HarnessError when no model can be asked."""
        if not self._model.is_on():
            raise ModelOff
        key, stop = (search_id, home.id), threading.Event()
        with self._lock:
            if key in self._stops:
                raise Busy
            self._stops[key] = stop
            self._current[key] = Exchange(question=text, at=self._clock(), is_private_open=is_private_open)
            thread = threading.Thread(
                target=self._answer, args=(key, home, stop), name="question", daemon=True
            )
            self._threads = [*(one for one in self._threads if one.is_alive()), thread]
            thread.start()

    def conversation(self, search_id: int, home_id: int) -> list[Exchange]:
        """The oldest question comes first."""
        with self._lock:
            current = self._current.get((search_id, home_id))
            stored = self._exchanges.of_home(search_id, home_id)
        return [*stored, current] if current else stored

    def is_old(self, search_id: int, home_id: int, exchange: Exchange) -> bool:
        """Whether the data that the answer rests on has changed since."""
        if exchange.state is not State.DONE:
            return False
        about = (home_id, search_id, exchange.is_private_open)
        return self._fingerprint(*about, exchange.looked_up) != exchange.fingerprint

    def stop(self, search_id: int, home_id: int) -> None:
        with self._lock:
            if stop := self._stops.get((search_id, home_id)):
                stop.set()

    def delete(self, search_id: int, home_id: int) -> None:
        """Forget the conversation. An answer that is being written stops, and nobody stores it."""
        with self._lock:
            if stop := self._stops.get((search_id, home_id)):
                stop.set()
            self._current.pop((search_id, home_id), None)
            self._exchanges.delete(search_id, home_id)

    def wait(self, seconds: float) -> None:
        """Until all questions have an answer. For tests."""
        for thread in self._threads:
            thread.join(seconds)

    def _answer(self, key: _Key, home: Home, stop: threading.Event) -> None:
        search_id, home_id = key
        asked = self._current[key]
        is_open, facts = asked.is_private_open, facts_for(home.home_type, self._questions.facts())
        if not is_open:  # The questions of the household say what it wishes.
            facts = {key: fact for key, fact in facts.items() if not fact.is_own}
        earlier = [
            one
            for one in self._exchanges.of_home(search_id, home_id)
            # An answer from before can hold the budget, so it stays out when the switch is off now.
            if is_open or not one.is_private_open
        ][-_MOST_EARLIER:]
        questions = "\n".join([*(one.question for one in earlier), asked.question])
        texts = named_texts(home)
        tools: set[str] = set()
        values: set[Decimal] = set()
        drafted = 0  # parts of the draft that the page has

        def evidence() -> Evidence:
            return Evidence(questions, texts, tools, values, facts)

        def report(event: Event) -> None:
            nonlocal drafted
            if stop.is_set():
                raise _Stopped
            match event:
                case ToolUse(tool, arguments):
                    look_up = LookUp(tool=tool, arguments=arguments)
                    current = self._current.get(key)
                    if current and look_up not in current.looked_up:
                        self._change(key, looked_up=(*current.looked_up, look_up))
                case ToolAnswer(tool, text):
                    tools.add(tool)
                    if tool != _TEXTS:
                        values.update(_values(text))
                case Draft(text):
                    parts = read_draft(text, evidence())
                    if len(parts) != drafted:
                        drafted = len(parts)
                        self._change(key, parts=tuple(parts))

        try:
            command = self._tools_for(home_id, search_id, is_open)
            before = [Earlier(one.question, " ".join(part.text for part in one.parts)) for one in earlier]
            question = question_about(asked.question, command, asked.at.date(), facts, before)
            reply = self._model.ask(Purpose.ASSISTANT, question, _VERSIONS, _TIMEOUT, report)
            parts, for_agent = read_answer(reply.answer, evidence())
            current = self._current.get(key)
            if current is None:
                raise _Stopped
            done = current.model_copy(
                update={
                    "parts": tuple(parts),
                    "question_for_agent": for_agent,
                    "model": reply.model,
                    "state": State.DONE,
                }
            )
            rests_on = self._fingerprint(home_id, search_id, is_open, done.looked_up)
            with self._lock:
                if stop.is_set():
                    raise _Stopped
                self._exchanges.add(search_id, home_id, done.model_copy(update={"fingerprint": rests_on}))
                del self._current[key]
        except _Stopped:
            self._change(key, state=State.STOPPED)
        except (ModelOff, HarnessError) as error:
            self._change(key, state=State.FAILED, problem=str(error))
        except Exception as error:
            # Without this, the page would show an answer that never ends.
            logging.getLogger(__name__).exception("cannot answer a question")
            problem = f"The question got no answer because of a fault: {type(error).__name__}"
            self._change(key, state=State.FAILED, problem=problem)
        finally:
            with self._lock:
                del self._stops[key]

    def _change(self, key: _Key, **changes: object) -> None:
        with self._lock:
            if current := self._current.get(key):  # The user can have deleted the conversation.
                self._current[key] = current.model_copy(update=changes)


def _values(text: str) -> set[Decimal]:
    try:
        return set(values_in(json.loads(text)))
    except ValueError:
        return set(values_in(text))
