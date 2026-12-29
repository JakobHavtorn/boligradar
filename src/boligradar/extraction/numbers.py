"""Finds numbers in a text, and checks that they come from known values."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from decimal import Decimal
from typing import NamedTuple

_SCALES = {
    **dict.fromkeys(("k", "thousand", "tusind", "tusinde", "t.kr."), 1_000),
    **dict.fromkeys(("million", "millions", "millioner", "mio.", "mio", "m kr."), 1_000_000),
    **dict.fromkeys(("billion", "billions", "milliard", "milliarder", "mia.", "mia"), 1_000_000_000),
}
_WORDS = "|".join(re.escape(word) for word in sorted(_SCALES, key=len, reverse=True))
_NUMBER = re.compile(
    rf"(?P<about>\b(?:about|around|roughly|approximately|nearly|almost|cirka|ca\.|omkring|omtrent|knap|godt)"
    rf"\s+(?:kr\.?\s*|DKK\s*)?|~\s*)?"
    rf"(?:(?<![\w.,])|(?<=\bkr\.)|(?<=\bkr)|(?<=\bDKK))"
    rf"(?P<digits>\d{{1,3}}(?:[.,\u00a0\u202f ]\d{{3}})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)(?!\d)"
    rf"(?:\s*(?P<scale>{_WORDS})(?!\w))?",
    re.IGNORECASE,
)
# What _NUMBER leaves out must not pass in silence. A short one is a name, such as "m2", "K3" or "BR18".
_OTHER_DIGITS = re.compile(r"\d{3,}")
# Without "tres" and "firs", which are words in other languages too.
_IN_WORDS = re.compile(
    r"\b(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million"
    r"|tyve|tredive|fyrre|halvtreds|halvfjerds|halvfems|hundrede?|tusinde?|million(?:er)?)(?:[ -]"
    r"(?:hundred|thousand|million|hundrede?|tusinde?|million(?:er)?))*\b",
    re.IGNORECASE,
)
_NEAR = Decimal("0.03")  # how far a rounded number can be from the value: 3%
_ABOUT = Decimal("0.05")  # and one with a word such as "about"


class Written(NamedTuple):
    """A number as someone wrote it."""

    text: str
    readings: tuple[Decimal, ...]  # "2.500" can be 2500 and 2.5. Empty for "twenty thousand".
    scale: int  # 1,000,000 for "2.5 million"
    is_about: bool


def numbers_in(text: str) -> Iterator[Written]:
    """Each number in digits, and then those that we can only see, but not read."""
    rest = list(text)
    for found in _NUMBER.finditer(text):
        scale = _SCALES[found["scale"].lower()] if found["scale"] else 1
        yield Written(found[0].strip(), _readings(found["digits"]), scale, bool(found["about"]))
        rest[found.start() : found.end()] = "\n" * len(found[0])
    for found in _OTHER_DIGITS.finditer("".join(rest)):
        yield Written(found[0], (Decimal(found[0]),), 1, is_about=False)
    for found in _IN_WORDS.finditer("".join(rest)):
        yield Written(found[0], (), 1, is_about=False)


def _readings(digits: str) -> tuple[Decimal, ...]:
    digits = re.sub(r"[\u00a0\u202f ]", "", digits)
    marks = [one for one in digits if one in ".,"]
    if not marks:
        return (Decimal(digits),)
    if len(set(marks)) == 2:  # The last mark is the decimal one.
        whole, _, rest = digits.rpartition(marks[-1])
        return (Decimal(f"{re.sub('[.,]', '', whole)}.{rest}"),)
    as_thousands = Decimal(re.sub("[.,]", "", digits))
    if len(marks) > 1:
        return (as_thousands,)
    as_decimal = Decimal(digits.replace(",", "."))
    return (as_thousands, as_decimal) if len(digits.partition(marks[0])[2]) == 3 else (as_decimal,)


def values_in(data: object) -> Iterator[Decimal]:
    """Every number in a JSON value, also those in its texts, such as a date."""
    match data:
        case bool() | None:
            return
        case int() | float():
            yield abs(Decimal(str(data)))
        case str():
            for written in numbers_in(data):
                yield from (reading * written.scale for reading in written.readings)
            for year, month, day in re.findall(r"\b(\d{4})-(\d\d)-(\d\d)", data):
                yield from (Decimal(year), Decimal(month), Decimal(day))
        case dict():
            for key, value in data.items():
                yield from values_in(key)
                yield from values_in(value)
        case list() | tuple():
            for value in data:
                yield from values_in(value)


def unknown_numbers(text: str, known: Iterable[Decimal]) -> list[str]:
    """The numbers in the text that are no rounded form of a known value, as they are written."""
    values = set(known)
    return [
        written.text
        for written in numbers_in(text)
        if not any(_fits(written, reading, value) for reading in written.readings for value in values)
    ]


def _fits(written: Written, reading: Decimal, value: Decimal) -> bool:
    """Whether the number is this value, rounded to the digits that the text shows."""
    number = reading * written.scale
    if number == value:
        return True
    _, digits, exponent = reading.as_tuple()
    assert isinstance(exponent, int)
    step = Decimal(10) ** exponent * written.scale
    if written.is_about:
        # The zeros at the end of "about 20,000" say how coarse it is.
        text = "".join(map(str, digits))
        step *= Decimal(10) ** (len(text) - len(text.rstrip("0")))
    most = min(step / 2, number * (_ABOUT if written.is_about else _NEAR))
    return abs(number - value) <= most
