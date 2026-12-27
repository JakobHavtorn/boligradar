"""What the costs of an apartment say, and do not say, about its association (ejerforening)."""

from __future__ import annotations

import re
from collections.abc import Sequence
from decimal import Decimal
from typing import NamedTuple

from boligradar.model import Home, HomeType

# The loan of an association, as listings write about it. A loan of the buyer is not one of these.
_LOAN = re.compile(
    r"\bfælles(lån|gæld)|\b(ejer)?foreningen(s)?\b[^.!?\n]{0,60}\b(lån|lånet|gæld|gælden)\b", re.IGNORECASE
)
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÆØÅ])|\n+")
_LONGEST_QUOTE = 300
_MOST_QUOTES = 3


class Remark(NamedTuple):
    """Something that the reader must know about the costs, because no amount can say it."""

    label: str
    text: str
    quotes: tuple[str, ...] = ()  # the words of the listing itself
    is_known: bool = False  # whether we know the amount that the remark is about


def association_remarks(home: Home) -> list[Remark]:
    """None for a home without an association that we know of."""
    if home.home_type is not HomeType.APARTMENT:
        return []
    fields = home.fields
    texts = [listing.text for listing in home.ranked if listing.text]
    return [_fee(fields.owner_cost, fields.association_fee), _loan(texts)]


def _fee(owner_cost: Decimal | None, fee: Decimal | None) -> Remark:
    label = "Fee to the association (fællesudgifter)"
    rule = "By law the owner cost includes it, without heat, water and other consumption."
    if fee is None:
        return Remark(label, f"{rule} The listing does not state the fee on its own, so we cannot check it.")
    if owner_cost is not None and fee > owner_cost:
        return Remark(
            label,
            f"{rule} But the fee is higher than the owner cost, so the real cost is probably higher.",
            is_known=True,
        )
    return Remark(label, f"{rule} We do not add the fee a second time.", is_known=True)


def _loan(texts: Sequence[str]) -> Remark:
    label = "Loan of the association (fælleslån)"
    advice = (
        "The payments can be a part of the owner cost. Your share of the debt can come on top of the price. "
        "Ask the agent."
    )
    quotes = loan_quotes(texts)
    if quotes:
        return Remark(label, f"Not counted here, because the listing only writes about it. {advice}", quotes)
    return Remark(label, f"Not known. We found nothing about a loan, and that does not mean none. {advice}")


def loan_quotes(texts: Sequence[str]) -> tuple[str, ...]:
    """The sentences about a loan of the association, also one that says that there is none."""
    sentences = [" ".join(one.split()) for text in texts for one in _SENTENCE.split(text)]
    found = dict.fromkeys(one for one in sentences if _LOAN.search(one))
    return tuple(
        one if len(one) <= _LONGEST_QUOTE else f"{one[:_LONGEST_QUOTE]}…"
        for one in list(found)[:_MOST_QUOTES]
    )
