"""Estate: the pages of the homes that the chain Estate sells."""

from __future__ import annotations

import re
from datetime import date

from selectolax.lexbor import LexborNode

from boligradar.sources.base import TermsCheck
from boligradar.sources.nykredit import NykreditChain, PageForm, economy_table, home_table
from boligradar.sources.values import energy_label

_LABEL_CLASS = re.compile(r"-rated-(\S+)")


def _drawn_label(value: LexborNode) -> str | None:
    """The energy label. The page shows it as a picture, and only the class of the picture names it."""
    picture = value.css_first(".case-facts__rating")
    if picture is None:
        if value.text(strip=True):
            raise ValueError("the energy label has a new form")
        return None
    match = _LABEL_CLASS.search(picture.attributes.get("class") or "")
    # The site's style sheet has the class "-rated--" for a home without a label.
    if match and match[1] == "-":
        return None
    label = energy_label(match[1]) if match else None
    if label is None:
        raise ValueError("not an energy label that we know")
    return label


class Estate(NykreditChain):
    name = "Estate"
    terms = TermsCheck(
        checked=date(2026, 12, 27),
        result="No terms for use of the website found, by a web search and through the links on its pages. "
        "robots.txt allows the listing pages and the sitemaps.",
    )
    reader_version = 2
    site_name = "estate"
    form = PageForm(
        home=home_table(rows=".case-info__property__info__main__facts__item", cells="dt, dd"),
        economy=economy_table(cells="span, strong"),
        energy_label=_drawn_label,
        # The map has a choice of nearby places, and each choice holds the coordinates of the home.
        place="[data-poi][data-latitude]",
        latitude="data-latitude",
        longitude="data-longitude",
    )
