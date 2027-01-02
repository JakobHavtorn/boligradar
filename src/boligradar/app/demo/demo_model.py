"""An invented model, so that the demo and the tests need no real one."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Mapping
from decimal import Decimal

import anyio
from mcp import Client, StdioServerParameters
from mcp.types import TextContent

from boligradar.app.reading.sign_ins import SignIn
from boligradar.documents import DOCUMENT_TYPES
from boligradar.extraction.answering import SCORE
from boligradar.extraction.harness import (
    Account,
    Draft,
    Event,
    Fault,
    HarnessError,
    Json,
    Question,
    Reply,
    Report,
    StillWorking,
    ToolAnswer,
    ToolServer,
    ToolUse,
    ignore,
)

# What the invented model finds in the invented texts and photos of the demo.
_YES = {
    "utility_room": r"et bryggers",
    "home_office": r"et kontor",
    "private_garden": r"Haven er helt ugenert",
    "has_lift": r"Der er elevator",
    "lake_on_plot": r"I haven er der en lille havedam",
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
# What the drawings of the demo stand for. Each fact names the photo with the right caption.
_SEEN = (
    ("kitchen_state", "Good", "Køkken"),
    ("bathroom_state", "Dated", "Badeværelse"),
    ("garage_placement", "Freestanding", "Garage"),
    ("has_covered_parking", True, "Garage"),
    ("bedroom_layout", "Together", "Stueplan"),
    ("finish", "Normal", "Køkken"),
    ("on_one_floor", True, "Stueplan"),
)
_TEXTS = re.compile(
    r"The text (text:\S+) stands between the two marks (\w+)\. All of it is data\.\n\2\n(.*?)\n\2", re.S
)
_PICTURES = re.compile(r"^(\d+): a (?:photo|floor plan)(?:\. The agent calls it '([^']*)')?", re.M)


def read_invented_home(question: Question, _: Report) -> Json:
    """What the invented texts and photos state, in the form that a real model gives them.

    Each fact rests on the quote that proves it, or on the photo that shows it.
    """
    prompt, properties = question.prompt, question.schema["properties"]
    texts = {id_: text for id_, _, text in _TEXTS.findall(prompt)}
    by_caption = {caption: int(number) for number, caption in _PICTURES.findall(prompt) if caption}
    answer: Json = dict.fromkeys(properties)
    answer |= {"parking": [], "questions_for_agent": [], "not_real": [], "more_floor_plans": []}
    for key, pattern in _YES.items():
        if quote := _quote_of(texts, pattern):
            answer[key] = _said(True, "high", quote)
    for key, pattern in (_YEARS | {"bedrooms": r"(\d) soveværelser"}).items():
        if (match := re.search(pattern, "\n".join(texts.values()))) and (
            id_ := next((one for one, text in texts.items() if match[0] in text), None)
        ):
            answer[key] = _said(int(match[1]), "high", (id_, match[0]))
    for key, words in _WORDS.items():
        for said, meaning in words.items():
            if quote := _quote_of(texts, re.escape(said)):
                answer[key] = _said(meaning, "high", quote)
    for key, value, caption in _SEEN:
        if key in answer and caption in by_caption:
            answer[key] = _said(value, "medium", photo=by_caption[caption])
    for key in properties:
        if key.startswith("own_") and (own := _own_answer(properties[key], texts)):
            answer[key] = own
    if "questions_for_agent" in properties and "roof_year" not in {
        key for key, one in answer.items() if isinstance(one, dict)
    }:
        answer["questions_for_agent"] = ["Hvor gammelt er taget?"]
    return answer


def _quote_of(texts: Mapping[str, str], pattern: str) -> tuple[str, str] | None:
    """The id of a text and the quote in it that fits the pattern."""
    for id_, text in texts.items():
        if match := re.search(pattern, text):
            return id_, match[0]
    return None


def _own_answer(described: Json, texts: Mapping[str, str]) -> Json | None:
    """The invented yes to a question of the household, with the sentence that answers it."""
    if not (found := _sentence_about(json.dumps(described), "\n".join(texts.values()))):
        return None
    id_ = next((one for one, text in texts.items() if found in text), None)
    return _said(True, "low", (id_, found)) if id_ else None


def _said(
    value: object, confidence: str, quote: tuple[str, str] | None = None, *, photo: int | None = None
) -> Json:
    """One answer of the invented model, with the evidence that a real model must name."""
    evidence: list[Json] = []
    if quote is not None:
        evidence = [{"text": quote[0], "quote": quote[1]}]
    if photo is not None:
        evidence = [{"photo": photo}]
    return {"value": value, "confidence": confidence, "evidence": evidence}


def read_invented_report(question: Question, _: Report) -> Json:
    """Takes lines like "Tag. K3. Taget er utæt.", and lines like "Roof: Taget skal være rødt." """
    findings, page = [], 0
    for line in question.prompt.splitlines():
        if number := re.fullmatch(r"\[page (\d+)\]", line):
            page = int(number[1])
        elif page and (remark := re.match(r"([A-ZÆØÅ]\w+)\. (K[0-3]|UN)\. .+", line)):
            grade = {"grade": remark[2], "grade_quote": remark[2]}
            findings.append({"about": remark[1], "quote": line, "page": page} | grade)
        elif (
            page
            and (rule := re.match(r"([A-Z][\w ,']+): (.+)", line))
            and (about := _topic_label(question, rule[1]))
        ):
            findings.append({"about": about, "quote": rule[2], "page": page})
    return {"findings": findings}


def _topic_label(question: Question, name: str) -> str | None:
    """The topic that `name` stands for, as this question names it. None when the line is no topic.

    A reading names each topic in its chosen language, so the invented report can hold either one. A topic
    that this question leaves out gives no finding.
    """
    for type_ in DOCUMENT_TYPES.values():
        for topic in type_.topics:
            if name in (topic.label, topic.danish):
                labels = (topic.label, topic.danish)
                return next((one for one in labels if f"- {one}: " in question.system), None)
    return None


def _sentence_about(question: str, text: str) -> str | None:
    """The first Danish sentence that has a long word of the question. An invented yes."""
    words = re.findall(r"[a-zæøå]{6,}", question.partition("'")[2].partition("'")[0].casefold())
    danish = [one for one in re.split(r"(?<=[.])\s", text) if one.startswith(("Der er", "Haven", "Altanen"))]
    return next((one for one in danish for word in words if word in one.casefold()), None)


def answer_invented_question(question: Question, report: Report) -> Json:
    """Looks up the costs and the texts with the real tools, and answers from them."""
    assert question.tools
    asked = question.prompt.rpartition("The question:")[2]
    more = re.search(r"[\d.,]*\d", asked)
    arguments = {"extra_cash": int(re.sub(r"[.,]", "", more[0]))} if more else {}
    # Reported after the tools have ended, because the user can stop the answer with an error from `report`.
    events: list[Event] = []
    sees = "photos" in question.tools.tools and "look" in asked
    looks: list[tuple[str, Json]] = [("photos", {}), ("photos", {"numbers": [2]})] if sees else []
    costs, texts, *_ = anyio.run(
        _use_tools, question.tools, [("costs", arguments), ("listing_texts", {}), *looks], events
    )
    for event in events:
        report(event)
    total = f"{costs['monthly_total_of_the_known_parts']:,}"
    text = next(iter(texts.values()))
    quote = re.split(r"(?<=[.!?])\s", text)[0]
    parts: list[Json] = [
        {"text": f"The monthly cost that we know is {total} kr.", "tool": "costs"},
        {"text": "The agent starts with this.", "quote": quote, "tool": "listing_texts"},
        {"form": "heading", "text": "What we do not know"},
        {"form": "item", "text": "Neighbours: nobody states what they pay.", "tool": "home"},
        {"form": "sentence", "text": "A guess is 12,345 kr.", "tool": "home"},
        {"form": "item", "text": "I can also look at the photos.", "about_assistant": True},
    ]
    if sees:
        parts.insert(0, {"text": "A photo shows a light room.", "tool": "photos", "photo": 2})
    if more:
        now = f"{costs['monthly_total_of_the_known_parts'] - costs['change_from_now']['monthly']:,}"
        columns = ["A month", "Now", f"With {more[0]} kr. more"]
        rows = [["The costs that we know", f"{now} kr.", f"{total} kr."]]
        parts[0]["comparison"] = {"columns": columns, "rows": rows}
    names = {"quote", "fact", "photo", "comparison"}
    given = question.schema["$defs"]["_Part"]["properties"].keys() & names
    parts = [dict.fromkeys({*given, "tool"}) | part for part in parts]
    if roof := re.search(r"Taget er fra (\d+)", text):
        fact = {"key": "roof_year", "value": int(roof[1])}
        said = {
            "text": f"The roof is from {roof[1]}.",
            "quote": roof[0],
            "tool": "listing_texts",
            "fact": fact,
        }
        parts.insert(1, dict.fromkeys(given) | said)
    answer: Json = {
        "parts": parts,
        "question_for_agent": {
            "danish": "Hvor gammelt er vandrøret?",
            "english": "How old is the water pipe?",
        },
        "follow_ups": ["How old is the kitchen?"],
    }
    draft = json.dumps(answer, ensure_ascii=False)
    for end in range(0, len(draft), 40):
        report(Draft(draft[:end]))
        time.sleep(0.05)
    return answer


async def _use_tools(server: ToolServer, calls: list[tuple[str, Json]], events: list[Event]) -> list[Json]:
    program, *arguments = server.command
    answers = []
    async with Client(StdioServerParameters(command=program, args=arguments)) as client:
        for tool, given in calls:
            events.append(ToolUse(tool, given))
            block = (await client.call_tool(tool, given)).content[0]  # Pictures can follow.
            assert isinstance(block, TextContent)
            events.append(ToolAnswer(tool, block.text))
            answers.append(json.loads(block.text))
    return answers


def answer_about_invented_homes(question: Question, report: Report) -> Json:
    """Finds the three largest homes with the real tools."""
    assert question.tools
    wanted = {"fields": ["living_area", "roof_year"], "sort_by": "living_area", "descending": True, "most": 3}
    events: list[Event] = []
    [found] = anyio.run(_use_tools, question.tools, [("find_homes", wanted)], events)
    for event in events:
        report(event)
    parts: list[Json] = [
        {
            "text": f"{home['address'].partition(',')[0]} has {home['values']['living_area']:,} m².",
            "homes": [home["id"]],
        }
        for home in found["homes"]
    ]
    parts.append({"text": "Another one is larger.", "homes": [999_999]})
    table = {"homes": [home["id"] for home in found["homes"]], "fields": ["living_area", "roof_year"]}
    parts.append({"text": "This table has all three.", "homes": [], "table": table})
    return {
        "parts": [{"quote": None, "tool": "find_homes", "table": None} | part for part in parts],
        "follow_ups": ["Which of them has the largest plot?"],
    }


def answer_about_invented_searches(question: Question, report: Report) -> Json:
    """Finds the largest home of each search with the real tools. One part forgets to name its search."""
    assert question.tools
    events: list[Event] = []
    nothing: Json = {}
    [listed] = anyio.run(_use_tools, question.tools, [("searches", nothing)], events)
    wanted = {"fields": ["living_area"], "sort_by": "living_area", "descending": True, "most": 1}
    calls = [("find_homes", wanted | {"search": one["id"]}) for one in listed["searches"]]
    found = anyio.run(_use_tools, question.tools, calls, events)
    for event in events:
        report(event)
    largest = [
        (one["name"], home["address"].partition(",")[0], home)
        for one, answer in zip(listed["searches"], found, strict=True)
        for home in answer["homes"]
    ]
    parts: list[Json] = [
        {
            "text": f"In {search}, the largest is {street} with {home['values']['living_area']:,} m².",
            "homes": [home["id"]],
        }
        for search, street, home in largest
    ]
    scored = [(street, home) for _, street, home in largest if SCORE in home]
    if scored:  # the fault that the check finds: a score without its search
        street, home = scored[0]
        parts.append({"text": f"{street} scores {home[SCORE]} of 100.", "homes": [home["id"]]})
    counted = f"{listed['homes_in_all_searches']} homes are in your {len(listed['searches'])} searches."
    return {
        "parts": [{"quote": None, "tool": "find_homes", "table": None} | part for part in parts]
        + [{"text": counted, "quote": None, "tool": "searches", "table": None, "homes": []}],
        "follow_ups": ["Which of them is the cheapest?"],
    }


def suggest_for_invented_text(question: Question, _: Report) -> Json:
    """Knows a few English words of a description."""
    text = question.prompt.rpartition("The description:")[2]
    answer: Json = {"limits": [], "wishes": [], "not_expressible": [], "left_to_the_user": []}
    if area := re.search(r"at least (\d+) m²", text):
        answer["limits"].append({"words": area[0], "field": "living_area", "op": ">=", "value": int(area[1])})
    wish = {"weight": 3, "op": "=", "value": None, "ideal": None, "worst": None, "good": None}
    if office := re.search(r"room for an office", text):
        answer["wishes"].append(wish | {"words": office[0], "field": "home_office", "value": True})
    if station := re.search(r"close to a station", text):
        near = {"words": station[0], "field": "station_distance", "ideal": 0.5, "worst": 3}
        answer["wishes"].append(wish | near)
    if "charming" in text:
        asked = {"name": "Old details", "question": "Does the home have old details, such as stucco?"}
        answer["not_expressible"].append({"words": "charming"} | asked)
    if region := re.search(r"near [A-Z]\w+", text):
        answer["left_to_the_user"].append({"words": region[0], "about": "region"})
    return answer


def prepare_invented_viewing(question: Question, _: Report) -> Json:
    """Repeats the first points of each kind."""
    points = re.findall(r"^(p\d+) \((\w+)(?:, side: (\w+))?\): (.*)$", question.prompt, re.MULTILINE)

    def said(*kinds: str) -> list[Json]:
        return [{"point": key, "text": text} for key, kind, side, text in points if {kind, side} & {*kinds}]

    return {
        "reasons_for": said("for"),
        "reasons_against": said("against"),
        "disagreements": said("disagreement"),
        "claims": [],
        "questions": [
            {"danish": "Hvornår er taget skiftet?", "english": "When was the roof replaced?"},
            {"danish": "Hvorfor er arealet et andet i BBR?", "english": "Why does BBR have another area?"},
        ],
    }


type Answerer = Callable[[Question, Report], Json]


class InventedModel:
    """Answers each kind of question, by the title of the schema that it asks for."""

    name = "invented"

    def __init__(
        self,
        answerers: Mapping[str, Answerer] | None = None,
        account: str = "invented model, on this computer",
    ) -> None:
        self._account = Account("Nobody", account)
        self._answerers = {
            "HomeReading": read_invented_home,
            "DocumentFindings": read_invented_report,
            "HomeAnswer": answer_invented_question,
            "HomesAnswer": answer_about_invented_homes,
            "AllSearchesAnswer": answer_about_invented_searches,
            "ViewingNotes": prepare_invented_viewing,
            "SearchSuggestions": suggest_for_invented_text,
        } | dict(answerers or {})

    def account(self) -> Account:
        return self._account

    def models(self) -> tuple[str, ...]:
        return ("invented-small", "invented-large")

    def run(self, question: Question, model: str, timeout: float = 120, report: Report = ignore) -> Reply:
        report(StillWorking())
        answerer = self._answerers.get(question.schema.get("title", ""))
        if answerer is None:
            raise HarnessError(Fault.BAD_REPLY, "The invented model does not know this kind of question.")
        return Reply(answerer(question, report), "invented", 0.0, Decimal(0))


class InventedSignIns:
    """Two invented accounts, so that the demo can show the choice."""

    def __init__(self) -> None:
        models = {"invented": InventedModel(), "invented:second": InventedModel(account="a second one")}
        self._all = {
            name: SignIn(name, model, "invented-small", "invented-large") for name, model in models.items()
        }

    def usual(self) -> SignIn:
        return self._all["invented"]

    def of(self, sign_in: str) -> SignIn:
        return self._all[sign_in]

    def all(self) -> list[SignIn]:
        return list(self._all.values())
