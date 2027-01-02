"""How often a model is right about a fact, in homes where a person has checked it."""

from __future__ import annotations

from collections.abc import Iterable
from typing import NamedTuple

from boligradar.model import FactValue, Sentence, TextKey, sentence

ENOUGH = 10  # homes that state a fact. With fewer, the share says nothing.
_GOOD = 0.9


class Accuracy(NamedTuple):
    """Counts of homes. An unstated fact that the model leaves out counts as `silent`."""

    right: int = 0
    wrong: int = 0  # another value than the one that is stated
    missed: int = 0  # stated, and the model found nothing
    invented: int = 0  # not stated, and the model gave a value
    silent: int = 0

    @classmethod
    def of(cls, pairs: Iterable[tuple[FactValue | None, FactValue | None]]) -> Accuracy:
        """From what the person says and what the model says. None means "not stated"."""
        counts = dict.fromkeys(cls._fields, 0)
        for person, model in pairs:
            if person is None:
                counts["silent" if model is None else "invented"] += 1
            elif model is None:
                counts["missed"] += 1
            else:
                counts["right" if _is_same(person, model) else "wrong"] += 1
        return cls(**counts)

    def plus(self, other: Accuracy) -> Accuracy:
        return Accuracy(*(one + more for one, more in zip(self, other, strict=True)))

    @property
    def stated(self) -> int:
        return self.right + self.wrong + self.missed

    @property
    def is_enough(self) -> bool:
        return self.stated >= ENOUGH

    @property
    def is_good(self) -> bool:
        """Whether a limit can trust it. An invented value hides a home as easily as a wrong one."""
        return self.is_enough and self.right >= _GOOD * (self.stated + self.invented)

    def in_words(self, states: TextKey) -> Sentence:
        """`states` is the key that says who states the fact, such as the text or the photos."""
        if not any(self):
            return sentence(TextKey.ACCURACY_NOT_MEASURED)
        key = (
            states
            if self.is_enough
            else (
                TextKey.ACCURACY_TEXT_TOO_FEW
                if states is TextKey.ACCURACY_TEXT
                else TextKey.ACCURACY_PHOTOS_TOO_FEW
            )
        )
        return sentence(key, str(self.right), str(self.stated), str(self.invented))


def _is_same(one: FactValue, other: FactValue) -> bool:
    """1 and True are equal in Python, and they are different answers."""
    return type(one) is type(other) and one == other
