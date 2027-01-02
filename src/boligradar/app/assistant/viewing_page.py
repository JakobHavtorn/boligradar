"""Writes the page for a viewing: one file to print, or to read on a phone without this tool."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from html import escape

from boligradar.app.assistant.viewing_desk import Preparation
from boligradar.extraction.briefing import AgentQuestion, Claim, Reason, Verdict
from boligradar.model import Language

# The page has no program and loads nothing.
ONLY_TEXT = "default-src 'none'; style-src 'unsafe-inline'"

_STYLE = """
body { font: 16px/1.45 system-ui, sans-serif; max-width: 44rem; margin: 1.5rem auto; padding: 0 1rem; }
h1 { font-size: 1.5rem; margin-bottom: 0; } h2 { font-size: 1.1rem; margin: 1.4rem 0 .3rem; }
ul, ol { padding-left: 1.3rem; margin: 0; } li { margin-bottom: .6rem; break-inside: avoid; }
small { display: block; color: #555; } .check { list-style: none; padding-left: 0; }
.check li::before { content: "\\2610\\00a0"; } .contradicts { font-weight: 600; }
@media print { body { font-size: 11pt; margin: 0; } h2 { break-after: avoid; } }
"""

# The words of the page itself, in both languages. What the model wrote keeps the language of its day.
_DA_MONTHS = (
    "januar",
    "februar",
    "marts",
    "april",
    "maj",
    "juni",
    "juli",
    "august",
    "september",
    "oktober",
    "november",
    "december",
)


@dataclass(frozen=True)
class _PageTexts:
    lang: str
    title: str  # {title}
    asking_price: str  # {price}
    made_on: str  # {date} {time}
    seen_from: str  # {search}
    without_search: str
    about: str
    sections: tuple[str, str, str, str, str, str]  # for, against, disagreements, claims, unknown, questions
    nothing: str
    fit: str
    do_not_fit: str


_EN = _PageTexts(
    lang="en",
    title="Viewing of {title}",
    asking_price="Asking price: {price}",
    made_on="Made on {date} at {time} from the data of then. ",
    seen_from="Seen from your search {search}. ",
    without_search="Without your search. ",
    about="A model chose and worded the points, and it can be wrong. The small lines are from Boligradar.",
    sections=(
        "What speaks for it",
        "What speaks against it",
        "Where the sources disagree",
        "What the listing claims, beside the registers",
        "What nobody states",
        "Questions for the agent",
    ),
    nothing="Nothing.",
    fit="These fit.",
    do_not_fit="These do not fit.",
)
_DA = _PageTexts(
    lang="da",
    title="Fremvisning af {title}",
    asking_price="Pris: {price}",
    made_on="Lavet den {date} kl. {time} ud fra dataene fra dengang. ",
    seen_from="Set fra din søgning {search}. ",
    without_search="Uden din søgning. ",
    about=(
        "En model valgte og formulerede punkterne, og den kan tage fejl. De små linjer kommer fra Boligradar."
    ),
    sections=(
        "Hvad der taler for den",
        "Hvad der taler imod den",
        "Hvor kilderne er uenige",
        "Hvad annonsen påstår, i forhold til registrene",
        "Hvad ingen oplyser",
        "Spørgsmål til ejendomsmægleren",
    ),
    nothing="Intet.",
    fit="De passer.",
    do_not_fit="De passer ikke.",
)


def _date(time: datetime, language: Language | None) -> str:
    if language is Language.DANISH:
        return f"{time.day}. {_DA_MONTHS[time.month - 1]} {time.year}"
    return f"{time:%d %B %Y}"


def write_page(made: Preparation, language: Language | None = None) -> str:
    """All values go through `escape`, because the listings and the model wrote them."""
    words = _DA if language is Language.DANISH else _EN
    at = made.at.astimezone()
    notes = made.briefing
    looked_from = words.seen_from.format(search=escape(made.search)) if made.search else words.without_search
    for_, against, disagree, claims, unknown, questions = words.sections
    parts = [
        f'<!DOCTYPE html><html lang="{words.lang}"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{words.title.format(title=escape(made.title))}</title><style>{_STYLE}</style></head><body>",
        f"<h1>{escape(made.title)}</h1><p>{words.asking_price.format(price=escape(made.price))}</p>",
        f"<small>{words.made_on.format(date=_date(at, language), time=at.strftime('%H:%M'))} ",
        f"{looked_from} ",
        f"{words.about}</small>",
        _section(for_, map(_reason, notes.reasons_for), words.nothing),
        _section(against, map(_reason, notes.reasons_against), words.nothing),
        _section(disagree, map(_reason, notes.disagreements), words.nothing),
        _section(claims, (_claim(one, words) for one in notes.claims), words.nothing),
        _section(unknown, map(escape, made.unknown), words.nothing),
        _section(questions, map(_question, notes.questions), words.nothing, "check"),
        "</body></html>",
    ]
    return "\n".join(parts)


def _section(title: str, items: Iterable[str], nothing: str, style: str = "") -> str:
    rows = "".join(f"<li>{item}</li>" for item in items)
    return f'<h2>{title}</h2><ul class="{style}">{rows}</ul>' if rows else f"<h2>{title}</h2><p>{nothing}</p>"


def _reason(one: Reason) -> str:
    evidence = f"<small>{escape(one.evidence)}</small>" if one.evidence != one.text else ""
    return escape(one.text) + evidence


def _claim(one: Claim, words: _PageTexts) -> str:
    verdict = words.do_not_fit if one.verdict is Verdict.CONTRADICTS else words.fit
    return (
        f'<q lang="da">{escape(one.quote)}</q> ({escape(one.source)}). {escape(one.fact)}. '
        f'<span class="{one.verdict}">{verdict}</span>'
    )


def _question(one: AgentQuestion) -> str:
    return f'<span lang="da">{escape(one.danish)}</span><small>{escape(one.english)}</small>'
