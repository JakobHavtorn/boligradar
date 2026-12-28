"""An invented model, so that the demo and the tests need no real one."""

from __future__ import annotations

import re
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

# What the invented model finds in the invented texts of the demo.
_YES = {
    "utility_room": r"et bryggers",
    "home_office": r"et kontor",
    "private_garden": r"Haven er helt ugenert",
    "lift": r"Der er elevator",
}
_YEARS = {"roof_year": r"Taget er fra (\d+)", "kitchen_year": r"Køkkenet er fra (\d+)"}
_WORDS = {
    "garden_direction": {
        "Haven vender mod syd": "South",
        "Haven vender mod vest": "West",
        "Haven vender mod nord": "North",
        "Haven vender mod øst": "East",
    },
    "balcony_direction": {
        "Altanen vender mod syd": "South",
        "Altanen vender mod vest": "West",
        "Altanen vender mod nord": "North",
        "Altanen vender mod øst": "East",
    },
    "condition": {"i god stand": "Maintained", "skal renoveres": "Needs work"},
}


def read_invented_text(question: Question, _: Report) -> Json:
    """The facts that the invented text states, in the form that a real model gives them."""
    text, properties = question.prompt, question.schema["properties"]
    found: dict[str, tuple[object, str]] = {}
    for key, pattern in _YES.items():
        if match := re.search(pattern, text):
            found[key] = True, match[0]
    for key, pattern in (_YEARS | {"bedrooms": r"(\d) soveværelser"}).items():
        if match := re.search(pattern, text):
            found[key] = int(match[1]), match[0]
    for key, words in _WORDS.items():
        for quote, meaning in words.items():
            if quote in text:
                found[key] = meaning, quote
    answer: Json = dict.fromkeys(properties)
    for key in {"parking", "questions_for_agent"} & set(properties):
        answer[key] = []
    if "questions_for_agent" in properties and "roof_year" not in found:
        answer["questions_for_agent"] = ["Hvor gammelt er taget?"]
    for key, (value, quote) in found.items():
        if key in properties:
            answer[key] = {"value": value, "quote": quote, "confidence": "high"}
    return answer


type Answerer = Callable[[Question, Report], Json]


class InventedModel:
    """Answers each kind of question, by the title of the schema that it asks for."""

    name = "invented"

    def __init__(self, answerers: Mapping[str, Answerer] | None = None) -> None:
        self._answerers = {"HomeFacts": read_invented_text} | dict(answerers or {})

    def account(self) -> Account:
        return Account("Nobody", "invented model, on this computer")

    def run(self, question: Question, model: str, timeout: float = 120, report: Report = ignore) -> Reply:
        report(StillWorking())
        answerer = self._answerers.get(question.schema.get("title", ""))
        if answerer is None:
            raise HarnessError(Fault.BAD_REPLY, "The invented model does not know this kind of question.")
        return Reply(answerer(question, report), "invented", 0.0, Decimal(0))
