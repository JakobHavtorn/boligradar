"""Invented pages with the structure that EDC used on 27 December 2026."""

import json

CASE = "12300456"
LINK = f"https://www.edc.dk/alle-boliger/villa/8000-aarhus-c/proevevej-7a/{CASE}/"
# The fact tables of the page. "rooms" has all rooms, then the bedrooms and the like.
HOME = {
    "livingArea": "129 m²",
    "areaBasement": "10 m²",
    "areaWeighted": "0 m²",
    "rooms": "7/5",
    "areaLand": "1.402 m²",
    "numberOfFloors": "2",
    "yearBuilt": "1937",
    "yearRebuilt": "1965",
    "energyRating": "D",
    "salesPeriod": "19 dage",
}
ECONOMY = {
    "price": "2.195.000 kr.",
    "squareMeterPrice": "17.016 kr.",
    "ownerExpensesTotalMonthly": "2.841 kr.",
    "cashPriceChange": "-3,00 %",
}
TEXT = "Et <b>dejligt</b> hus.<br />Med garage &amp; have på række 5:T3."


def _picture(name, *widths):
    sources = [
        {"src": f"https://billeder.edc.dk/edcmedia/{name}_{width}.jpg", "width": width} for width in widths
    ]
    return {"kind": "image", "sources": sources, "alt": "Prøvevej 7A"}


def view(**changes):
    """What the page knows about the home. `changes` replaces values."""
    return {
        "caseNumber": CASE,
        "headline": "Hus med have",
        "descriptionHtml": "$57",
        "address": "Prøvevej 7A, Landsby",
        "zipCode": "8000",
        "city": "Aarhus C",
        "isSold": False,
        "geoCoordinates": {"latitude": 56.15, "longitude": 10.2},
        "images": [_picture("one", 100, 1080, 3000), _picture("two", 100, 620)],
        "bluePrints": [_picture("plan", 1920)],
    } | changes


def _table(rows):
    items = [
        {"isHeader": False, "caseFactsKey": key, "label": key, "value": value, "items": "$undefined"}
        for key, value in rows.items()
    ]
    return {"title": "Fakta", "items": items}


def listing_page(home=HOME, economy=ECONOMY, data=None):
    shell = {
        "vm": view() if data is None else data,
        "caseFactsCarousel": {"facts": _table(home)},
        "keyFigures": _table(economy | {"priceHistoryLink": "$undefined"}),
    }
    content = ["$", "main", None, {"children": ["$", "$L56", None, shell]}]
    stream = (
        '1:"$Sreact.fragment"\n'
        '56:I[376162,["/chunk.js"],"CaseBody"]\n'
        f"57:T{len(TEXT.encode()):x},{TEXT}"
        f"53:{json.dumps(content, ensure_ascii=False)}\n"
        '58:["$","p",null,{"children":"Slut"}]'
    )
    # The site cuts the data at any place.
    pieces = [stream[at : at + 100] for at in range(0, len(stream), 100)]
    scripts = "".join(
        f"<script>self.__next_f.push({json.dumps([1, piece]).replace('<', chr(92) + 'u003c')})</script>"
        for piece in pieces
    )
    start = (
        "<script>(self.__next_f=self.__next_f||[]).push([0])</script><script>self.__next_f.push([0])</script>"
    )
    return f'<html><body><img alt="Garage"><p>Carport</p>{start}{scripts}</body></html>'
