"""Answers the questions of the user about homes, in the background."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from types import MappingProxyType
from typing import NamedTuple

from boligradar.app.exchange_store import About, Exchange, ExchangeStore, LookUp, State
from boligradar.app.home_store import now
from boligradar.app.model_desk import ModelDesk, ModelOff, Purpose, Versions
from boligradar.extraction.answering import (
    PROMPT_VERSION,
    SCHEMA_VERSION,
    Earlier,
    Evidence,
    read_answer,
    read_draft,
    said,
)
from boligradar.extraction.harness import Draft, Event, HarnessError, Question, ToolAnswer, ToolUse
from boligradar.extraction.numbers import values_in
from boligradar.facts import FactType
from boligradar.model import Language, Photo

_VERSIONS = Versions(PROMPT_VERSION, SCHEMA_VERSION)
_TIMEOUT = 300
_MOST_EARLIER = 10  # exchanges that go to the model again


class Busy(Exception):
    def __init__(self) -> None:
        super().__init__("The model still answers your last question here.")


class _Stopped(Exception):
    """The user stopped the answer."""


class Topic(NamedTuple):
    """What the desk needs to know about the home, or about the homes, of a question."""

    ask: Callable[..., Question]  # takes text, today and earlier
    texts: Mapping[str, str] = MappingProxyType({})  # of the one home, by source
    facts: Mapping[str, FactType] = MappingProxyType({})  # that the one home can have
    photos: Sequence[Photo] = ()  # of the one home, in the order that the tools number them
    notes: str = ""  # of ours, that the question has. Their numbers count too.


# Both take what the question is about, and whether private data is open.
type TopicOf = Callable[[About, bool], Topic]
type Fingerprint = Callable[[About, bool, Sequence[LookUp]], str]  # of what the tools say now


class QuestionDesk:
    def __init__(
        self,
        exchanges: ExchangeStore,
        model: ModelDesk,
        topic_of: TopicOf,
        fingerprint: Fingerprint,
        clock: Callable[[], datetime] = now,
        language: Callable[[], Language | None] = lambda: None,
    ) -> None:
        self._language = language  # the chosen one, read for each question
        self._exchanges = exchanges
        self._model = model
        self._topic_of = topic_of
        self._fingerprint = fingerprint
        self._clock = clock
        self._lock = threading.Lock()
        # The last question about each, until its answer is stored. One that failed is never stored.
        self._current: dict[About, Exchange] = {}
        self._stops: dict[About, threading.Event] = {}  # one for each answer that is being written
        self._threads: list[threading.Thread] = []

    def ask(self, about: About, text: str, *, is_private_open: bool) -> None:
        """Raises Busy, and ModelOff or HarnessError when no model can be asked."""
        if not self._model.is_on():
            raise ModelOff
        stop = threading.Event()
        with self._lock:
            if about in self._stops:
                raise Busy
            self._stops[about] = stop
            self._current[about] = Exchange(question=text, at=self._clock(), is_private_open=is_private_open)
            thread = threading.Thread(target=self._answer, args=(about, stop), name="question", daemon=True)
            self._threads = [*(one for one in self._threads if one.is_alive()), thread]
            thread.start()

    def answering(self) -> list[About]:
        """What the answers that are being written are about."""
        with self._lock:
            return list(self._stops)

    def conversation(self, about: About) -> list[Exchange]:
        """The oldest question comes first."""
        with self._lock:
            current = self._current.get(about)
            stored = self._exchanges.of(about)
        return [*stored, current] if current else stored

    def is_old(self, about: About, exchange: Exchange) -> bool:
        """Whether the data that the answer rests on has changed since."""
        if exchange.state is not State.DONE:
            return False
        is_open = exchange.is_private_open
        return any(self._fingerprint(about, is_open, (one,)) != one.fingerprint for one in exchange.looked_up)

    def stop(self, about: About) -> None:
        with self._lock:
            if stop := self._stops.get(about):
                stop.set()

    def delete(self, about: About) -> None:
        """Forget the conversation. An answer that is being written stops, and nobody stores it."""
        with self._lock:
            if stop := self._stops.get(about):
                stop.set()
            self._current.pop(about, None)
            self._exchanges.delete(about)

    def wait(self, seconds: float) -> None:
        """Until all questions have an answer. For tests."""
        for thread in self._threads:
            thread.join(seconds)

    def _answer(self, about: About, stop: threading.Event) -> None:
        asked = self._current[about]
        is_open = asked.is_private_open
        earlier = [
            one
            for one in self._exchanges.of(about)
            # An answer from before can hold the budget, so it stays out when the switch is off now.
            if is_open or not one.is_private_open
        ][-_MOST_EARLIER:]
        questions = "\n".join([*(one.question for one in earlier), asked.question])
        evidence = Evidence(questions)
        looked_up: list[LookUp] = []
        drafted = 0  # parts of the draft that the page has

        def report(event: Event) -> None:
            nonlocal drafted
            if stop.is_set():
                raise _Stopped
            match event:
                case ToolUse(tool, arguments):
                    look_up = LookUp(tool=tool, arguments=arguments)
                    if all((one.tool, one.arguments) != (tool, arguments) for one in looked_up):
                        # Data can change while the model writes, so the end of the answer is too late.
                        now = self._fingerprint(about, is_open, (look_up,))
                        looked_up.append(look_up.model_copy(update={"fingerprint": now}))
                        self._change(about, looked_up=tuple(looked_up))
                case ToolAnswer(tool, text):
                    evidence.add(tool, text)
                    self._change(about, remarks=tuple(evidence.remarks))
                case Draft(text):
                    parts = read_draft(text, evidence)
                    if len(parts) != drafted:
                        drafted = len(parts)
                        self._change(about, parts=tuple(parts))

        try:
            topic = self._topic_of(about, is_open)
            evidence.texts, evidence.facts, evidence.photos = topic.texts, topic.facts, topic.photos
            evidence.values.update(values_in(topic.notes))
            before = [Earlier(one.question, said(one.parts)) for one in earlier]
            asked_in = self._language()
            question = topic.ask(asked.question, today=asked.at.date(), earlier=before, language=asked_in)
            reply = self._model.ask(Purpose.ASSISTANT, question, _VERSIONS, _TIMEOUT, report)
            answer = read_answer(reply.answer, evidence)
            current = self._current.get(about)
            if current is None:
                raise _Stopped
            done = current.model_copy(
                update={
                    "parts": tuple(answer.parts),
                    "question_for_agent": answer.question_for_agent,
                    "follow_ups": answer.follow_ups,
                    "model": reply.model,
                    "state": State.DONE,
                }
            )
            with self._lock:
                if stop.is_set():
                    raise _Stopped
                self._exchanges.add(about, done)
                del self._current[about]
        except _Stopped:
            self._change(about, state=State.STOPPED)
        except (ModelOff, HarnessError) as error:
            self._change(about, state=State.FAILED, problem=str(error))
        except Exception as error:
            # Without this, the page would show an answer that never ends.
            logging.getLogger(__name__).exception("cannot answer a question")
            problem = f"The question got no answer because of a fault: {type(error).__name__}"
            self._change(about, state=State.FAILED, problem=problem)
        finally:
            with self._lock:
                del self._stops[about]

    def _change(self, about: About, **changes: object) -> None:
        with self._lock:
            if current := self._current.get(about):  # The user can have deleted the conversation.
                self._current[about] = current.model_copy(update=changes)
