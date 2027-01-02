"""Reads the sentences that the server stored, and writes them for a column.

A sentence of the server is stored as its key and its values (ADR 0001), so the page writes it in the
chosen language. A column from before the keys holds one English text, and an error that we did not
plan is a text too. Both stay as they are: the reader gives them the `raw` key, and the page shows them
in the language that they were written in.

The message of a run holds one of three shapes, each from its own time: the warnings of a run, each
with its kind, site and homes; the sentences that a run stored before the kinds; or one English text.
The reader tells them apart by what parses, never by guessing.
"""

from __future__ import annotations

import json
from collections.abc import Sequence

from pydantic import TypeAdapter, ValidationError

from boligradar.model import Sentence, SourceWarning, unkeyed

_MANY = TypeAdapter(list[Sentence])
_WARNINGS = TypeAdapter(list[SourceWarning])


def one(text: str) -> Sentence:
    """The sentence of a column. A column from before the keys holds an English text, which stays as it is."""
    try:
        return Sentence.model_validate_json(text)
    except ValidationError:
        return unkeyed(text)


def many(text: str) -> tuple[Sentence, ...]:
    """The sentences of a column, one warning after another.

    A column from before the keys holds one English text, which stays as it is.
    """
    try:
        return tuple(_MANY.validate_json(text))
    except ValidationError:
        return (unkeyed(text),)


def runs(text: str) -> tuple[SourceWarning | Sentence, ...]:
    """What a run left in its message column: its warnings, or the sentences of a run from before them.

    The warnings carry their kind, site and homes. A column from before the keys holds one English
    text, which stays as it is.
    """
    try:
        stored = json.loads(text)
    except ValueError:
        return (unkeyed(text),)
    if not isinstance(stored, list):
        return (unkeyed(text),)
    try:
        return tuple(_WARNINGS.validate_python(stored))
    except ValidationError:
        pass
    try:
        return tuple(_MANY.validate_python(stored))
    except ValidationError:
        return (unkeyed(text),)


def write(sentences: Sequence[Sentence]) -> str:
    """The sentences as a column holds them."""
    return _MANY.dump_json(list(sentences)).decode()


def write_runs(messages: Sequence[Sentence | SourceWarning]) -> str:
    """The messages of a run as the column holds them: warnings with their kind, or plain sentences."""
    warnings = [one for one in messages if isinstance(one, SourceWarning)]
    if len(warnings) == len(messages):
        return _WARNINGS.dump_json(warnings).decode()
    return write([one for one in messages if isinstance(one, Sentence)])
