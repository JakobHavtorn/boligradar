"""Facts that a model extracts from a listing, and the check that its quotes are real."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator
from rapidfuzz.distance import Levenshtein

SCHEMA_VERSION = "0.2"

Source = Literal["listing", "condition_report", "electrical_report", "energy_label", "photo"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Fact[T](Strict):
    """One claim. value=None means "not stated", which is different from "no"."""

    value: T | None
    quote: str | None  # exact text from the source; None for photos
    source: Source | None
    photo_index: int | None = None
    confidence: Literal["high", "medium", "low"]

    @model_validator(mode="after")
    def evidence_matches_value(self) -> Fact[T]:
        if self.value is None:
            if self.quote is not None:
                raise ValueError("a fact without a value cannot have a quote")
        elif self.source is None:
            raise ValueError("a fact with a value needs a source")
        elif self.source == "photo":
            if self.photo_index is None:
                raise ValueError("a fact from a photo needs photo_index")
        elif not self.quote or not self.quote.strip():
            raise ValueError("a fact from text needs a quote")
        return self


class CoveredParking(Strict):
    """One garage or carport. A home can have several."""

    enclosure: Fact[Literal["closed", "open"]]  # closed = garage, open = carport
    cars: Fact[int]
    placement: Fact[Literal["integrated", "attached", "freestanding"]]
    ev_charger: Fact[bool]


class HomeExtraction(Strict):
    condition: Fact[Literal["new", "renovated", "maintained", "dated", "full_renovation"]]
    attachment: Fact[Literal["detached", "semi", "terraced", "apartment"]]
    bedrooms: Fact[int]
    kitchen_year: Fact[int]
    bathroom_year: Fact[int]
    roof_year: Fact[int]
    has_covered_parking: Fact[bool]  # False only if the source says there is none
    covered_parking: list[CoveredParking]
    red_flags: list[Fact[str]]
    questions_for_agent: list[str]

    @model_validator(mode="after")
    def parking_agrees(self) -> HomeExtraction:
        if self.has_covered_parking.value is False and self.covered_parking:
            raise ValueError("a home without covered parking cannot list a garage or carport")
        return self


# --- Quote check ---------------------------------------------------------------


class Candidate(BaseModel):
    text: str
    similarity: float  # 0-1, from edit distance


class Rejection(BaseModel):
    path: str  # e.g. "covered_parking.0.cars"
    value: object
    failed_quote: str
    source: str
    closest: list[Candidate]


_TRANSLATE = str.maketrans(
    {"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u00ad": None}
)


def normalise(text: str) -> str:
    """Remove differences that don't matter: case, whitespace, dash and quote styles."""
    text = unicodedata.normalize("NFKC", text).translate(_TRANSLATE)
    return re.sub(r"\s+", " ", text).strip().casefold()


def quote_exists(quote: str, source_text: str) -> bool:
    needle = normalise(quote)
    if not needle:
        return False
    # Whole words only, so "2 biler" does not match inside "12 biler".
    return re.search(rf"(?<!\w){re.escape(needle)}(?!\w)", normalise(source_text)) is not None


def closest_quotes(quote: str, source_text: str, k: int = 3) -> list[Candidate]:
    """The k most similar, non-overlapping passages, copied exactly from the source."""
    words = [(m.start(), m.end()) for m in re.finditer(r"\S+", source_text)]
    n = len(quote.split())
    if not words or not n:
        return []
    target = normalise(quote)
    scored = []
    for size in {max(1, n - 2), max(1, n - 1), n, n + 1, n + 2}:
        size = min(size, len(words))
        for i in range(len(words) - size + 1):
            start, end = words[i][0], words[i + size - 1][1]
            text = source_text[start:end]
            scored.append((Levenshtein.normalized_similarity(target, normalise(text)), start, end))
    scored.sort(key=lambda s: (-s[0], s[1]))
    picked: list[tuple[float, int, int]] = []
    for score, start, end in scored:
        if all(end <= s or start >= e for _, s, e in picked):
            picked.append((score, start, end))
        if len(picked) == k:
            break
    return [Candidate(text=source_text[s:e], similarity=round(score, 3)) for score, s, e in picked]


def iter_facts(node: object, path: str = "") -> Iterator[tuple[str, Fact[Any]]]:
    if isinstance(node, Fact):
        yield path, node
    elif isinstance(node, BaseModel):
        for name in type(node).model_fields:
            yield from iter_facts(getattr(node, name), f"{path}.{name}".lstrip("."))
    elif isinstance(node, list):
        for i, item in enumerate(node):
            yield from iter_facts(item, f"{path}.{i}")


def check_quotes(extraction: HomeExtraction, sources: dict[str, str]) -> list[Rejection]:
    rejected = []
    for path, fact in iter_facts(extraction):
        if fact.value is None or fact.source == "photo" or fact.source is None or fact.quote is None:
            continue
        text = sources.get(fact.source, "")
        if not quote_exists(fact.quote, text):
            rejected.append(
                Rejection(
                    path=path,
                    value=fact.value,
                    failed_quote=fact.quote,
                    source=fact.source,
                    closest=closest_quotes(fact.quote, text),
                )
            )
    return rejected


def retry_prompt(rejections: list[Rejection]) -> str:
    lines = [
        "These facts were rejected because the quote is not in the source text.",
        "For each one, read the source again and decide what it supports. Then either:",
        "- give an exact quote that supports the value,",
        "- correct the value and give an exact quote that supports it, or",
        "- set value, quote and source to null if the source does not state it.",
        "The passages listed are only the most similar text. They may be about something else,",
        "so do not pick one just because it matches.",
    ]
    for r in rejections:
        lines += [
            "",
            f"Fact: {r.path}",
            f"Value: {r.value!r}",
            f"Source: {r.source}",
            f"Failed quote: {r.failed_quote!r}",
        ]
        lines += [f"Similar ({c.similarity:.0%}): {c.text!r}" for c in r.closest] or [
            "Similar: none, the source is empty"
        ]
    return "\n".join(lines)
