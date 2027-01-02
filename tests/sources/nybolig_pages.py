"""Invented pages with the structure that Nybolig used on 27 December 2026."""

import json

CASE = "n8912340000567"
LINK = f"https://www.nybolig.dk/villa/8000/proevevej/n891234/{CASE}"

HOME = {
    "Boligareal": "129 m&sup2;",
    "K&#230;lderst&#248;rrelse": "10 m&sup2;",
    "Stue/V&#230;relser": "2/5",
    "Plan": "2 plan",
    "Bygget/Ombygget": "1937/1965",
    "Grundst&#248;rrelse": "1402 m&sup2;",
    "Energim&#230;rke": "D",
}
ECONOMY = {
    "Kontantpris": "2.195.000",
    "Ejerudgift pr. md.": "2.841",
    "Udbetaling": "110.000",
    "Brutto ekskl. ejerudgift": "12.345",
    "Netto ekskl. ejerudgift": "10.123",
}
TEXT = (
    '<div class="property-description__text-container"><h2>Hus med have</h2>'
    '<div class="wysiwyg"><p>Et <b>dejligt</b> hus.<br>Med garage &amp; have.</p></div></div>'
)
MAP = '<div class="map-thumb-wrap" data-long="10.2" data-lat="56.15"></div>'

# The page names the shop that handles the sale in a tracking script, and links the shop's page.
BROKER_ID = "891234"
BROKER = (
    "<script>var vt = {tracking: {}};"
    f"vt.tracking.brokerId = '{BROKER_ID}';"
    "vt.tracking.brokerName = 'Nybolig Pr&oslash;veby';</script>"
    '<div class="broker-details__contact"><a href="/ejendomsmaeglere/midtjylland/nybolig-proeveby" '
    'class="broker-details__contact-businessname">Nybolig Prøveby</a></div>'
)
SHOP_LINK = "/ejendomsmaeglere/midtjylland/nybolig-proeveby"


def shop_page(name="Nybolig Prøveby", email="8000@nybolig.dk"):
    """The page of the shop, which holds the shop in its linked data, beside a page block."""
    agent = {
        "@type": "RealEstateAgent",
        "name": name,
        "email": email,
        "address": {"@type": "PostalAddress", "streetAddress": "Prøvevej 1"},
    }
    data = json.dumps([{"@type": "WebPage", "name": name}, agent])
    return f'<html><body><script type="application/ld+json">{data}</script></body></html>'


MEDIA = "https://nybolig.mindworking.eu/api/mediaData"
PHOTOS = (
    f'<img class="slider-image__image lazy" src="{MEDIA}/one?w=2100" data-image-type="Køkken">'
    f'<img class="slider-image__image" src="{MEDIA}/sofa" data-image-type="Nybolig Visual — Stue '
    '(visualisering nr. 7)">'
    f'<img class="floorplan__drawing lazy" src="{MEDIA}/plan?w=2100">'
)


def linked(**changes):
    """The page's JSON-LD. `changes` replaces values of the home."""
    home = {
        "@type": "House",
        "description": "<b>Hus med have</b>Et dejligt hus.",
        "numberOfRooms": 7,
        "name": "Prøvevej 7A, 8000 Aarhus C",
        "address": {"streetAddress": "Prøvevej 7A", "postalCode": "8000", "addressLocality": "Aarhus C"},
    }
    return {"@type": "RealEstateListing", "datePosted": "2026-12-08", "mainEntity": home | changes}


def _rows(kind, rows):
    return "".join(
        f'<div class="{kind}"><span>{label}</span>\n<span>{value}</span></div>'
        for label, value in rows.items()
    )


def listing_page(home=HOME, economy=ECONOMY, data=None, text=TEXT, place=MAP, link=LINK, broker=BROKER):
    facts = _rows("case-facts__box-inner-wrap", {f"{label}: ": value for label, value in home.items()})
    # The site shows a help link among the facts, and an empty line below the economy.
    facts += '<div class="case-facts__box-inner-wrap"><span>Energiforbedring: </span><a>Lær mere</a></div>'
    money = _rows("financial-detail__line-wrap", economy) + '<div class="financial-detail__line-wrap"></div>'
    script = f'<script type="application/ld+json">{json.dumps(linked() if data is None else data)}</script>'
    photos = PHOTOS + '<img alt="Garage"><p>Carport</p>'
    head = f'<head><link rel="canonical" href="{link}"></head>'
    return f"<html>{head}<body>{broker}{facts}{money}{script}{photos}{text}{place}</body></html>"
