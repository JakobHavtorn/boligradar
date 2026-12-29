import json
from datetime import date
from decimal import Decimal

import pytest

from boligradar.extraction.answering import Doubt, Evidence, question_about, read_answer, read_draft
from boligradar.extraction.harness import HarnessError, ToolServer

EVIDENCE = Evidence(
    "What if we put in 200,000 kr. more?",
    {"danbolig": "Taget er fra 2015. Haven er stor.", "home": "Der er 12 m til skoven."},
    {"costs", "listing_texts"},
    [Decimal(16_450)],
)


def check(text, quote=None, tool="costs"):
    answer = {"parts": [{"text": text, "quote": quote, "tool": tool}], "question_for_agent": None}
    [[part], _] = read_answer(answer, EVIDENCE)
    return part


def test_a_quote_shows_as_it_stands_in_its_listing():
    part = check("The roof is from 2015.", "taget er  fra 2015", "listing_texts")
    assert (part.quote, part.source, part.doubts) == ("Taget er fra 2015", "danbolig", ())


def test_a_quote_that_nobody_wrote_never_shows():
    part = check("The roof is from 2016.", "Taget er fra 2016", "listing_texts")
    assert (part.quote, part.numbers) == (None, ("2016",))
    assert part.doubts == (Doubt.NO_SUCH_QUOTE, Doubt.UNKNOWN_NUMBER)


def test_numbers_come_from_a_tool_or_from_the_user():
    assert check("With 200,000 kr. more, it is 16,450 kr. a month.").doubts == ()
    part = check("You save 700 kr. a month.")
    assert (part.doubts, part.numbers) == ((Doubt.UNKNOWN_NUMBER,), ("700",))


def test_a_part_must_rest_on_something_that_the_model_looked_up():
    assert check("It is a fine home.", tool="registers").doubts == (Doubt.NO_BASIS,)
    assert check("It is a fine home.", tool=None).doubts == (Doubt.NO_BASIS,)


def test_a_draft_gives_the_parts_that_are_complete():
    parts = [{"text": f"Part {name}", "quote": None, "tool": "costs"} for name in "ab"]
    whole = json.dumps({"parts": parts, "question_for_agent": None})
    counts = [len(read_draft(whole[:end], EVIDENCE)) for end in range(len(whole) + 1)]
    assert counts == sorted(counts)
    assert set(counts) == {0, 1, 2}
    assert all(part.text in ("Part a", "Part b") for part in read_draft(whole[:-3], EVIDENCE))


def test_an_answer_in_another_form_is_a_fault():
    with pytest.raises(HarnessError):
        read_answer({"parts": "yes"}, EVIDENCE)


def test_the_model_can_only_name_tools_that_exist():
    question = question_about(
        "How old is it?", ToolServer("x", ("run",), ("home", "costs")), date(2026, 12, 28)
    )
    names = question.schema["$defs"]["_Part"]["properties"]["tool"]["anyOf"][0]["enum"]
    assert names == ["home", "costs"]
    assert "28 December 2026" in question.prompt
