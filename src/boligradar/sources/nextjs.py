"""Reads the data in a page that Next.js made.

The page sends its data in pieces, in one script for each piece. Together they are a list of rows. A row has a
number and holds either JSON or a long text. A string such as "$57" in the JSON stands for the text in row 57.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from typing import Any, NamedTuple

from selectolax.lexbor import LexborHTMLParser

_PUSH = re.compile(r"self\.__next_f\.push\((.*)\)", re.DOTALL)
_TEXT_PIECE = 1  # the kind of a piece that belongs to the rows
_LONG_TEXT = re.compile(rb"T([0-9a-f]+),")
_REFERENCE = re.compile(r"\$([0-9a-f]+)")


class NextData(NamedTuple):
    values: list[Any]  # the JSON of each row that has JSON
    texts: dict[str, str]  # the long texts, by row number

    def objects(self) -> Iterator[dict[str, Any]]:
        """All objects in the data, the outer ones first."""
        for value in self.values:
            yield from objects_in(value)

    def text(self, value: str | None) -> str | None:
        """The text that this string in the data stands for."""
        if value is None or value == "$undefined":
            return None
        if value.startswith("$$"):
            return value[1:]
        reference = _REFERENCE.fullmatch(value)
        return self.texts[reference[1]] if reference else value


def objects_in(value: Any) -> Iterator[dict[str, Any]]:
    """The objects inside a JSON value, with the value itself."""
    if isinstance(value, dict):
        yield value
        value = list(value.values())
    if isinstance(value, list):
        for one in value:
            yield from objects_in(one)


def next_data(tree: LexborHTMLParser) -> NextData:
    """The data of the page. It is empty for a page without any."""
    pieces = []
    for script in tree.css("script"):
        if match := _PUSH.fullmatch(script.text().strip()):
            piece = json.loads(match[1])
            if piece[0] == _TEXT_PIECE:
                pieces.append(piece[1])
    return _rows("".join(pieces).encode())


def _rows(data: bytes) -> NextData:
    """The rows. A long text states its length in bytes, and no line break follows it."""
    found = NextData([], {})
    at = 0
    while (colon := data.find(b":", at)) >= 0:
        number, start = data[at:colon].decode().strip(), colon + 1
        if long_text := _LONG_TEXT.match(data, start):
            at = long_text.end() + int(long_text[1], 16)
            found.texts[number] = data[long_text.end() : at].decode()
            continue
        end = data.find(b"\n", start)
        at = len(data) if end < 0 else end + 1
        try:
            found.values.append(json.loads(data[start:at]))
        except ValueError:
            continue  # a row about the page's own code, such as `I[...]`
    return found
