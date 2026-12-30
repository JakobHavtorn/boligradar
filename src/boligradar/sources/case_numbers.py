"""Reads the case numbers of selling agents. Every index that we use shows them in the same form."""

from __future__ import annotations

import re

from boligradar.model import ListingId

# How the case numbers of each chain look. Only forms that we have seen are here.
_FORMS = {
    "home": re.compile(r".*hom"),
    "Estate": re.compile(r".*est"),
    "Nybolig": re.compile(r".*nyb|\d{7}_\d{6}"),
    "EDC": re.compile(r"\d{8}"),
    "LokalBolig": re.compile(r"\d{2}-.*lok"),
    # The first digits are the office, and the index repeats them. Some offices put a hyphen after them.
    "RealMæglerne": re.compile(r"(\d{3})-?\d{4,5}\(\1\)"),
    # The rest have one office or a few. Its number, such as 1977, tells the agent as much as the letters do.
    "Lokalt Liebhaveri": re.compile(r"LL\d+(1977lok|\(1977\))"),
    "&Living": re.compile(r"\d{15}and"),
    "Lilienhoff": re.compile(r"\d{15}lil"),
    "Bjørn & Byskov": re.compile(r"\d{15}bjo"),
    "Gravelstone": re.compile(r"\d{15}gra"),
    "Nonbo & Eland": re.compile(r"\d{15}non"),
}
# How the agent itself writes the case number, for the agents whose pages we can read.
_OWN_NUMBERS = (
    ("home", re.compile(r"(\d{10})\d*hom"), r"\1"),
    ("Estate", re.compile(r"\d{4}(\d{7})(\d{6})est"), r"n\2\1"),
    ("Nybolig", re.compile(r"\d{4}(\d{7})(\d{6})nyb"), r"n\2\1"),
    ("Nybolig", re.compile(r"(\d{7})_\d{6}"), r"\1"),  # the six digits are the office
    ("EDC", re.compile(r"(\d{8})"), r"\1"),
    ("LokalBolig", re.compile(r"(\d{2}-X\d{7})\d{5}lok"), r"\1"),  # the five digits are the office
    ("RealMæglerne", re.compile(r"((\d{3})-?\d{4,5})\(\2\)"), r"\1"),  # the link keeps the hyphen
    ("Lokalt Liebhaveri", re.compile(r"(LL\d+)(?:1977lok|\(1977\))"), r"\1"),
    # The rest write 11 digits. The indexes add four digits for the office, and three letters.
    ("&Living", re.compile(r"(\d{11})\d{4}and"), r"\1"),
    ("Lilienhoff", re.compile(r"(\d{11})\d{4}lil"), r"\1"),
    ("Bjørn & Byskov", re.compile(r"(\d{11})\d{4}bjo"), r"\1"),
    ("Gravelstone", re.compile(r"(\d{11})\d{4}gra"), r"\1"),
    ("Nonbo & Eland", re.compile(r"(\d{11})\d{4}non"), r"\1"),
)


def chain_of(case: str) -> str | None:
    """The chain of the selling agent. None when the case number does not tell."""
    return next((chain for chain, form in _FORMS.items() if form.fullmatch(case)), None)


def seller_listing(case: str) -> ListingId | None:
    """The listing on the agent's own site, when the case number tells which one it is."""
    for agent, pattern, own_form in _OWN_NUMBERS:
        if match := pattern.fullmatch(case):
            return ListingId(source=agent, external_id=match.expand(own_form))
    return None
