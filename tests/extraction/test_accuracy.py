import pytest

from boligradar.extraction.accuracy import Accuracy
from boligradar.model import FactValue, TextKey, in_english


def test_each_pair_counts_once():
    pairs: list[tuple[FactValue | None, FactValue | None]] = [
        (True, True),
        (True, False),
        ("West", None),
        (None, 2015),
        (None, None),
        (1, True),
    ]
    assert Accuracy.of(pairs) == Accuracy(right=1, wrong=2, missed=1, invented=1, silent=1)


@pytest.mark.parametrize(
    ("accuracy", "words", "is_good"),
    [
        (Accuracy(), "not measured", False),
        (
            Accuracy(silent=2),
            "too few to tell: right in 0 of 0 homes where the sources state it, invented in 0",
            False,
        ),
        (
            Accuracy(right=1),
            "too few to tell: right in 1 of 1 homes where the sources state it, invented in 0",
            False,
        ),
        (
            Accuracy(right=9, silent=30),
            "too few to tell: right in 9 of 9 homes where the sources state it, invented in 0",
            False,
        ),
        (
            Accuracy(right=9, missed=1),
            "right in 9 of 10 homes where the sources state it, invented in 0",
            True,
        ),
        (
            Accuracy(right=9, missed=1, wrong=1, invented=1),
            "right in 9 of 11 homes where the sources state it, invented in 1",
            False,
        ),
        # An invented value can hide a home too.
        (
            Accuracy(right=10, invented=3),
            "right in 10 of 10 homes where the sources state it, invented in 3",
            False,
        ),
    ],
)
def test_a_share_needs_enough_homes(accuracy, words, is_good):
    assert (in_english(accuracy.in_words(TextKey.ACCURACY_HOME)), accuracy.is_good) == (words, is_good)
