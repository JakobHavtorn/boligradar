"""Checks that a quote is in its source."""

from __future__ import annotations

import re
import unicodedata
from typing import NamedTuple

from rapidfuzz.distance import Levenshtein

_TRANSLATE = str.maketrans(
    {"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u00ad": None}
)


class Passage(NamedTuple):
    text: str
    similarity: float  # 0 to 1, from the edit distance


def tidy(text: str) -> str:
    """The form in which we store and compare a source: a letter with a mark is one character."""
    return unicodedata.normalize("NFC", text)


def normalise(text: str) -> str:
    """Remove differences that do not matter: case, whitespace, and the styles of dashes and quotes."""
    return _fold(text)[0]


def _fold(text: str) -> tuple[str, list[int]]:
    """The normalised text, and for each of its characters the place in `text`."""
    folded: list[str] = []
    places: list[int] = []
    for place, character in enumerate(text):
        for one in unicodedata.normalize("NFKC", character).translate(_TRANSLATE).casefold():
            is_space = one.isspace()
            if is_space and (not folded or folded[-1] == " "):
                continue
            folded.append(" " if is_space else one)
            places.append(place)
    if folded and folded[-1] == " ":
        folded.pop()
        places.pop()
    return "".join(folded), places


def find_quote(quote: str, source: str) -> str | None:
    """The passage of the source that the quote repeats, exactly as it is written there."""
    return next((source[start:end] for start, end in find_places(quote, source)), None)


def find_places(quote: str, source: str) -> list[tuple[int, int]]:
    """Where in the source the quote stands: the start and the end of each passage."""
    needle = normalise(tidy(quote))
    if not needle:
        return []
    text, places = _fold(source)
    # Whole words only, so "2 biler" does not match inside "12 biler".
    found = re.finditer(rf"(?<!\w){re.escape(needle)}(?!\w)", text)
    return [(places[one.start()], places[one.end() - 1] + 1) for one in found]


def closest_passages(quote: str, source: str, most: int = 3) -> list[Passage]:
    """The most similar passages that do not overlap, copied exactly from the source."""
    words = [found.span() for found in re.finditer(r"\S+", source)]
    count = len(quote.split())
    if not words or not count:
        return []
    target = normalise(quote)
    scored = []
    for size in {min(max(1, count + more), len(words)) for more in range(-2, 3)}:
        for first in range(len(words) - size + 1):
            start, end = words[first][0], words[first + size - 1][1]
            score = Levenshtein.normalized_similarity(target, normalise(source[start:end]))
            scored.append((score, start, end))
    scored.sort(key=lambda one: (-one[0], one[1]))
    picked: list[tuple[float, int, int]] = []
    for score, start, end in scored:
        if all(end <= other_start or start >= other_end for _, other_start, other_end in picked):
            picked.append((score, start, end))
        if len(picked) == most:
            break
    return [Passage(source[start:end], round(score, 3)) for score, start, end in picked]


_WORDS = {
    1: "én|ét|one",
    2: "to|two",
    3: "tre|three",
    4: "fire|four",
    5: "fem|five",
    6: "seks|six",
    7: "syv|seven",
    8: "otte|eight",
    9: "ni|nine",
    10: "ti|ten",
    11: "elleve|eleven",
    12: "tolv|twelve",
}


def holds_number(quote: str, number: int, thing: str = "") -> bool:
    """Whether the number stands in the quote, as digits or as a Danish or English word.

    "En" and "et" are articles too. So they count as 1 only before the `thing`, which is a pattern, with at
    most one word between them.
    """
    words = _WORDS.get(number)
    # The 2 of "m²" is no number of its own.
    pattern = rf"(?<![\w.,])0*{number}(?!\d|[.,]\d)" + (rf"|\b(?:{words})\b" if words else "")
    if number == 1:
        pattern += rf"|\be[nt] (?!af\b)(?:\w+ )?\w*(?:{thing})"
    return re.search(pattern, normalise(quote)) is not None
