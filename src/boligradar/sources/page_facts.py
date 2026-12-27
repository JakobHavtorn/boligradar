"""Reads the facts of a listing page one by one, so that a changed part costs only its own facts."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from boligradar.model import Problem
from boligradar.sources.base import PageChanged
from boligradar.sources.values import UNEXPECTED_FORM


def read_facts[Page](
    page: Page, facts: Mapping[str, Callable[[Page], object]]
) -> tuple[dict[str, Any], tuple[Problem, ...]]:
    """The value of each fact, and the parts of the page that look changed. `facts` says how to read each."""
    read: dict[str, Any] = {}
    changed: dict[str, list[str]] = {}  # the facts that we could not read, by the part of the page
    for fact, find in facts.items():
        try:
            read[fact] = find(page)
        except PageChanged as error:
            changed.setdefault(error.missing, []).append(fact)
        except UNEXPECTED_FORM:
            changed.setdefault(f"the value for {fact.replace('_', ' ')}", []).append(fact)
    return read, tuple(Problem(part=part, facts=tuple(names)) for part, names in changed.items())
