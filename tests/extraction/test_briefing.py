import pytest

from boligradar.extraction.briefing import Brief, Point, Side, Verdict, question_about, read_notes
from boligradar.extraction.harness import HarnessError
from boligradar.model import Language

BRIEF = Brief(
    points={
        "p1": Point("warning", "Flood risk: marked by the municipality", Side.AGAINST),
        "p2": Point("wish", "Rooms: 7, and the wish is best at 8. It is met for 80%", Side.FOR),
        "p3": Point("disagreement", "Living area: home states 211; BBR states 150"),
        "p4": Point("limit", "Price: 5,000,000 kr., and the limit is at most 4,750,000 kr.", Side.AGAINST),
    },
    facts={"r1": "The building register (BBR), roof: Fibre cement", "r2": "Walls: Brick"},
    texts={"home": "Taget er nyt fra 2015. Huset er i mursten. Der er 142 m² bolig."},
)


def read(**changes):
    empty: dict[str, list[object]] = {
        "reasons_for": [],
        "reasons_against": [],
        "disagreements": [],
        "claims": [],
        "questions": [],
    }
    return read_notes(empty | changes, BRIEF)


def said(point, text="Good to know."):
    return {"point": point, "text": text}


def test_a_reason_stays_on_its_side_and_shows_our_words():
    notes = read(reasons_for=[said("p2"), said("p1"), said("p9"), said("p2")], reasons_against=[said("p1")])
    assert [(one.text, one.evidence) for one in notes.reasons_for] == [
        ("Good to know.", BRIEF.points["p2"].text)
    ]
    assert [one.evidence for one in notes.reasons_against] == [BRIEF.points["p1"].text]


def test_words_with_an_unknown_number_are_replaced():
    [reason] = read(reasons_for=[said("p2", "It has 9 rooms.")]).reasons_for
    assert reason.text == reason.evidence
    [reason] = read(reasons_for=[said("p2", "It has 7 rooms.")]).reasons_for
    assert reason.text == "It has 7 rooms."


def test_each_disagreement_shows_also_when_the_model_leaves_it_out():
    assert [one.text for one in read().disagreements] == [BRIEF.points["p3"].text]
    [one] = read(disagreements=[said("p3", "The sizes differ: 211, 150 and 142.")]).disagreements
    assert one.text == "The sizes differ: 211, 150 and 142."


def test_a_claim_needs_a_real_quote_and_a_real_fact():
    fits = {"quote": "Huset er i mursten", "fact": "r2", "verdict": "fits"}
    breaks = {"quote": "taget er nyt fra 2015", "fact": "r1", "verdict": "contradicts"}
    claims = read(
        claims=[fits, breaks, fits | {"quote": "Huset er i træ"}, fits | {"fact": "r7"}],
    ).claims
    assert [(one.verdict, one.quote, one.fact) for one in claims] == [
        (Verdict.CONTRADICTS, "Taget er nyt fra 2015", BRIEF.facts["r1"]),
        (Verdict.FITS, "Huset er i mursten", "Walls: Brick"),
    ]


def test_a_question_to_the_agent_does_not_show_a_limit():
    good = {"danish": "Er taget fra 2015?", "english": "Is the roof from 2015?"}
    limit = {"danish": "Kan prisen blive 4.750.000 kr.?", "english": "Can the price be 4,750,000 kr.?"}
    invented = {"danish": "Er vinduerne fra 1999?", "english": "Are the windows from 1999?"}
    assert [one.english for one in read(questions=[limit, good, invented]).questions] == [good["english"]]


def test_the_model_chooses_from_our_ids():
    question = question_about(BRIEF)
    assert question.schema["$defs"]["_Said"]["properties"]["point"]["enum"] == ["p1", "p2", "p3", "p4"]
    assert "p1 (warning, side: against): Flood risk" in question.prompt
    with pytest.raises(HarnessError):
        read(reasons_for=["p1"])
    assert BRIEF.fingerprint != BRIEF._replace(texts={}).fingerprint


def test_the_reasons_are_in_the_chosen_language_and_the_questions_in_danish_and_english():
    brief = Brief(points={}, facts={}, texts={})
    assert "plain English" in question_about(brief).system
    danish = question_about(brief, Language.DANISH).system
    assert "plain Danish" in danish
    assert "Give each in Danish and in\n  English" in danish
