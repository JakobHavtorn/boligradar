"""Writes the page for a viewing: one file to print, or to read on a phone without this tool."""

from __future__ import annotations

from collections.abc import Iterable
from html import escape

from boligradar.app.assistant.viewing_desk import Preparation
from boligradar.extraction.briefing import AgentQuestion, Claim, Reason, Verdict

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


def write_page(made: Preparation) -> str:
    """All values go through `escape`, because the listings and the model wrote them."""
    notes = made.briefing
    looked_from = f"Seen from your search {escape(made.search)}." if made.search else "Without your search."
    parts = [
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>Viewing of {escape(made.title)}</title><style>{_STYLE}</style></head><body>",
        f"<h1>{escape(made.title)}</h1><p>Asking price: {escape(made.price)}</p>",
        f"<small>Made on {made.at.astimezone():%d %B %Y at %H:%M} from the data of then. ",
        f"{looked_from} ",
        "A model chose and worded the points, and it can be wrong. ",
        "The small lines are from Boligradar.</small>",
        _section("What speaks for it", map(_reason, notes.reasons_for)),
        _section("What speaks against it", map(_reason, notes.reasons_against)),
        _section("Where the sources disagree", map(_reason, notes.disagreements)),
        _section("What the listing claims, beside the registers", map(_claim, notes.claims)),
        _section("What nobody states", map(escape, made.unknown)),
        _section("Questions for the agent", map(_question, notes.questions), "check"),
        "</body></html>",
    ]
    return "\n".join(parts)


def _section(title: str, items: Iterable[str], style: str = "") -> str:
    rows = "".join(f"<li>{item}</li>" for item in items)
    return f'<h2>{title}</h2><ul class="{style}">{rows}</ul>' if rows else f"<h2>{title}</h2><p>Nothing.</p>"


def _reason(one: Reason) -> str:
    evidence = f"<small>{escape(one.evidence)}</small>" if one.evidence != one.text else ""
    return escape(one.text) + evidence


def _claim(one: Claim) -> str:
    verdict = "These do not fit." if one.verdict is Verdict.CONTRADICTS else "These fit."
    return (
        f'<q lang="da">{escape(one.quote)}</q> ({escape(one.source)}). {escape(one.fact)}. '
        f'<span class="{one.verdict}">{verdict}</span>'
    )


def _question(one: AgentQuestion) -> str:
    return f'<span lang="da">{escape(one.danish)}</span><small>{escape(one.english)}</small>'
