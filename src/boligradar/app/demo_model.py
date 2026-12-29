"""An invented model, so that the demo and the tests need no real one."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from decimal import Decimal

from boligradar.extraction.harness import (
    Account,
    Fault,
    HarnessError,
    Json,
    Question,
    Reply,
    Report,
    StillWorking,
    ignore,
)

type Answerer = Callable[[Question, Report], Json]


class InventedModel:
    """Answers each kind of question, by the title of the schema that it asks for."""

    name = "invented"

    def __init__(self, answerers: Mapping[str, Answerer] | None = None) -> None:
        self._answerers = answerers or {}

    def account(self) -> Account:
        return Account("Nobody", "invented model, on this computer")

    def run(self, question: Question, model: str, timeout: float = 120, report: Report = ignore) -> Reply:
        report(StillWorking())
        answerer = self._answerers.get(question.schema.get("title", ""))
        if answerer is None:
            raise HarnessError(Fault.BAD_REPLY, "The invented model does not know this kind of question.")
        return Reply(answerer(question, report), "invented", 0.0, Decimal(0))
