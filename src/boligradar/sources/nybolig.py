"""Nybolig: the pages of the homes that the chain Nybolig sells."""

from __future__ import annotations

from datetime import date

from boligradar.sources.base import TermsCheck
from boligradar.sources.nykredit import NykreditChain, PageForm, economy_table, home_table
from boligradar.sources.values import energy_label


class Nybolig(NykreditChain):
    name = "Nybolig"
    terms = TermsCheck(
        checked=date(2026, 12, 26),
        result="No terms for use of the website found, by a web search and through the links on its pages. "
        "robots.txt allows the listing pages and the sitemaps.",
    )
    reader_version = 3
    site_name = "nybolig"
    form = PageForm(
        home=home_table(rows=".case-facts__box-inner-wrap", cells="span"),
        economy=economy_table(cells="span, strong"),
        energy_label=lambda value: energy_label(value.text(strip=True)),
        place=".map-thumb-wrap",
        latitude="data-lat",
        longitude="data-long",
    )
