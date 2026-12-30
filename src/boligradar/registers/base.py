"""What every public register offers, and the three ways in which it can answer."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import NamedTuple, Protocol

from shapely.errors import ShapelyError

USER_AGENT = "boligradar (+https://github.com/JakobHavtorn/boligradar)"
# What Python raises when a value has another form than we expect.
UNEXPECTED_FORM = (ArithmeticError, AttributeError, LookupError, TypeError, ValueError, ShapelyError)


class Found[T](NamedTuple):
    value: T


# Not a named tuple: an empty one counts as false, and code could take this answer for no answer.
@dataclass(frozen=True)
class NotFound:
    """The register answered that it has nothing."""


class Unavailable(NamedTuple):
    """The register did not answer, or we have no access. It never means "nothing"."""

    reason: str  # a sentence for the user, without the key


type Answer[T] = Found[T] | NotFound | Unavailable


class PublicRegister[Q, T](Protocol):
    name: str
    credit: str  # shown wherever the data is shown

    def lookup(self, questions: Sequence[Q]) -> list[Answer[T]]:
        """One answer for each question, in the same order. A fault is an answer too, so it never raises."""
        ...
