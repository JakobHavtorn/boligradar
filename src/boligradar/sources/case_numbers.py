"""Reads the case numbers of selling agents. Every index that we use shows them in the same form."""

from __future__ import annotations

import re

from boligradar.model import ListingId

# The end of a case number names the chain. Only endings that we have seen are here.
_CHAINS = {"hom": "home", "est": "Estate", "nyb": "Nybolig"}
# How the chain itself writes the case number, for the chains whose pages we can read.
_OWN_NUMBERS = {
    "home": (re.compile(r"(\d{10})\d*hom"), r"\1"),
    "Estate": (re.compile(r"\d{4}(\d{7})(\d{6})est"), r"n\2\1"),
    "Nybolig": (re.compile(r"\d{4}(\d{7})(\d{6})nyb"), r"n\2\1"),
}


def chain_of(case: str) -> str | None:
    """The chain of the selling agent. None when the case number does not tell."""
    return _CHAINS.get(case[-3:])


def seller_listing(case: str) -> ListingId | None:
    """The listing on the chain's own site, when the case number tells which one it is."""
    chain = chain_of(case)
    if chain is None or chain not in _OWN_NUMBERS:
        return None
    pattern, own_form = _OWN_NUMBERS[chain]
    match = pattern.fullmatch(case)
    return ListingId(source=chain, external_id=match.expand(own_form)) if match else None
