"""Reads the data in a page that Nuxt made.

It is a flat list. Each value inside an object or a list is the position of the real value.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any, NamedTuple

from selectolax.lexbor import LexborHTMLParser

from boligradar.sources.base import PageChanged

_WRAPPERS = {"Reactive", "ShallowReactive", "Ref", "ShallowRef"}


class Node(NamedTuple):
    """One object in the data."""

    page: str  # the name of the page, for messages
    values: list[Any]
    root: dict[str, int]

    def get(self, path: str) -> Any:
        """The value at a path such as "stats.rooms". None when the page leaves it empty.

        Raises `PageChanged` when the page does not have the name at all.
        """
        value: Any = self.root
        for name in path.split("."):
            if value is None:
                return None
            if name not in value:
                raise PageChanged(self.page, f'"{path}"')
            value = _at(self.values, value[name])
        return value

    def objects(self, path: str) -> Iterator[Node]:
        """The objects in the list at this path."""
        for position in self.get(path):
            found = _at(self.values, position)
            if not isinstance(found, dict):
                raise TypeError("not an object")
            yield Node(self.page, self.values, found)


def page_data(text: str, page: str) -> Node:
    """What the page loaded, by name. Another page raises one of the errors for an unexpected form."""
    script = LexborHTMLParser(text).css_first("script#__NUXT_DATA__")
    values = json.loads(script.text() if script else "")
    return Node(page, values, _at(values, _at(values, 0)["data"]))


def _at(values: list[Any], position: int) -> Any:
    """The value at this position. A negative position stands for a missing value."""
    if position < 0:
        return None
    value = values[position]
    is_wrapped = isinstance(value, list) and len(value) == 2 and value[0] in _WRAPPERS
    return values[value[1]] if is_wrapped else value
