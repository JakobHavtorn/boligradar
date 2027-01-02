"""Reads the sentences that the server stored, and writes them for a column.

A sentence of the server is stored as its key and its values (ADR 0001), so the page writes it in the
chosen language. A column from before the keys holds one English text, and an error that we did not
plan is a text too. Both stay as they are: the reader gives them the `raw` key, and the page shows them
in the language that they were written in.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import TypeAdapter, ValidationError

from boligradar.model import Sentence, unkeyed

_MANY = TypeAdapter(list[Sentence])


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


def write(sentences: Sequence[Sentence]) -> str:
    """The sentences as a column holds them."""
    return _MANY.dump_json(list(sentences)).decode()
