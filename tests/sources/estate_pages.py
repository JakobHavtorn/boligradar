"""Invented pages with the structure that Estate used on 27 December 2026."""

import json

from tests.sources.nybolig_pages import BROKER_ID, ECONOMY, TEXT, linked

CASE = "n8912340000567"
LINK = f"https://www.estate.dk/villa/8000/proevevej/n891234/{CASE}"

HOME = {
    "Boligtype:": "Villa",
    "Kontantpris": "2.195.000 kr.",
    "Boligareal:": "129 m&sup2;",
    "Stue/V&#230;relser:": "2/5",
    "K&#230;lderst&#248;rrelse:": "10 m&sup2;",
    "Plan:": "2 plan",
    "Bygget/Ombygget:": "1937/1965",
    "Grundst&#248;rrelse:": "1402 m&sup2;",
    "Energim&#230;rke:": '<span class="case-facts__rating -rated-D"></span>',
}
# Each choice of nearby places holds the coordinates of the home.
MAP = "".join(
    f'<input type="checkbox" data-poi="{kind}" data-longitude="10.2" data-latitude="56.15">'
    for kind in ("school", "transport")
)

# The page names the shop that handles the sale in a tracking script, and links the shop's page.
BROKER = (
    "<script>var vt = {tracking: {}};"
    f"vt.tracking.brokerId = '{BROKER_ID}';"
    "vt.tracking.brokerName = 'Estate Pr&oslash;veby';</script>"
    '<div class="broker-details__contact"><a href="/ejendomsmaeglere/midtjylland/estate-proeveby" '
    'class="broker-details__contact-businessname">Estate Prøveby</a></div>'
)
SHOP_LINK = "/ejendomsmaeglere/midtjylland/estate-proeveby"


def shop_page(name="Estate Prøveby", email="8000@estate.dk"):
    """The page of the shop, which holds the shop in its linked data, beside a page block."""
    agent = {
        "@type": "RealEstateAgent",
        "name": name,
        "email": email,
        "address": {"@type": "PostalAddress", "streetAddress": "Prøvevej 1"},
    }
    data = json.dumps([{"@type": "WebPage", "name": name}, agent])
    return f'<html><body><script type="application/ld+json">{data}</script></body></html>'


def listing_page(home=HOME, economy=ECONOMY, data=None, text=TEXT, place=MAP, link=LINK, broker=BROKER):
    row = "case-info__property__info__main__facts__item"
    facts = "".join(
        f'<div class="{row}"><dt>\n{label}\n</dt><dd>{value}</dd></div>' for label, value in home.items()
    )
    money = "".join(
        f'<div class="financial-detail__line-wrap"><span>{label}</span><strong>{value} kr.</strong></div>'
        for label, value in economy.items()
    )
    money += '<div class="financial-detail__line-wrap"><a>Tjek boligl&#229;n</a></div>'
    script = f'<script type="application/ld+json">{json.dumps(linked() if data is None else data)}</script>'
    head = f'<head><link rel="canonical" href="{link}"></head>'
    return f"<html>{head}<body>{broker}<dl>{facts}</dl>{money}{script}{text}{place}</body></html>"
