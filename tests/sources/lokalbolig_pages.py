"""Invented pages with the structure that LokalBolig used on 27 December 2026."""

import json
from typing import Any

from tests.sources.home_pages import replaced

CASE = "12-X0003456"
LINK = f"https://www.lokalbolig.dk/bolig/villa/aarhus-c/8000/pr%C3%B8vevej-7a/{CASE}"
LONG_TEXT = "Et dejligt hus.\n1:Med æbletræer i haven."

# The page names the shop that handles the sale: its contact button links the shop's page. The office in
# the case number is "12".
SHOP_LINK = "/ejendomsmaegler/praeveby"
SHOP_BUTTON = f'<a href="{SHOP_LINK}" class="btn">Kontakt LokalBolig Prøveby</a>'


def shop_page(name="LokalBolig Prøveby", email="praeveby@lokalbolig.dk"):
    """The page of one of the shops, which holds the shop in its linked data."""
    shop = {
        "@type": "RealEstateAgent",
        "name": name,
        "url": f"https://www.lokalbolig.dk{SHOP_LINK}",
        "email": email,
    }
    return (
        '<html><body><script id="shop-schema-jsonld" type="application/ld+json">'
        f"{json.dumps(shop)}</script></body></html>"
    )


def _picture(name, order, title, **parts):
    url = f"https://lokalbolig.io/e/1200w/https://photos.example/{name}.jpg"
    usual = {"url": url, "order": order, "title": title, "aiContent": "none", "mimeType": "image/jpeg"}
    return usual | parts


def case(**parts):
    """The data of one case. `parts` replaces values, by path with "__" between the names."""
    data: dict[str, Any] = {
        "caseNumber": CASE,
        "createdDate": "2026-12-08T08:19:50+01:00",
        "heading": "Hus med have",
        "teaser": "$2a",
        "body": "<p>Taget er <b>nyt</b>.<br></p>",
        "sections": [{"heading": "Stue", "body": "Med garage & carport."}],
        "areaHeading": None,
        "areaBody": "$undefined",
        "coordinates": {"latitude": 56.15, "longitude": 10.2, "staticMapBase64": "$2b"},
        "caseStatus": {"state": None, "text": None},
        "yearOfConstruction": 1937,
        "floorArea": 129,
        "plotArea": 1402,
        "roomCount": 7,
        "bathroomCount": 2,
        "toiletCount": 3,
        "floorCount": 2,
        "energyRating": "D",
        "caseDataGeneral": {"Boligtype": "Villa", "Grundareal": "1.402 m²"},
        "caseDataBuildings": [
            {"title": "Garage", "area": "18 m²"},
            {"title": "Integreret udestue", "area": "23 m²"},
        ],
        "address": {
            "streetName": "Prøvevej",
            "streetNumber": "7A",
            "floor": None,
            "doorLocation": None,
            "door": "7A",
            "zip": 8000,
            "city": "Aarhus C",
        },
        "monthlyOwnerCosts": 2841,
        "cashPrice": 2_195_000,
        "technicalPrice": None,
        "pictures": [
            _picture("one", 1, "Køkken"),
            _picture("one-upright", 1, "Køkken"),
            _picture("sofa", 2, "Stue", aiContent="staged"),
        ],
        "floorplans": [
            _picture("plan", 1, "Stueplan"),
            _picture("drawing", 2, "1. sal", mimeType="image/svg+xml"),
        ],
    }
    return replaced(data, parts)


def listing_page(data=None, long_text=LONG_TEXT, shop=SHOP_BUTTON):
    """The site sends the data in pieces. A piece can end anywhere, also inside a value."""
    others = [{"caseNumber": "12-x0003457", "cashPrice": 1}]
    shown = {"case": case() if data is None else data, "caseProperties": {"relatedCases": others}}
    rows = (
        '1:"$Sreact.fragment"\n:HL["/style.css","style"]\n7:I[12,["/chunk.js"],"default"]\n'
        f"2a:T{len(long_text.encode()):x},{long_text}"
        f"6:{json.dumps(['$', 'main', None, {'children': ['$', '$L7', None, shown]}], ensure_ascii=False)}\n"
    )
    middle = rows.index("cashPrice")
    calls = ["(self.__next_f=self.__next_f||[]).push([0])"]
    calls += [f"self.__next_f.push({json.dumps([1, piece])})" for piece in (rows[:middle], rows[middle:])]
    scripts = "".join(f"<script>{call}</script>" for call in calls)
    # The page links the page of the shop that handles the sale, and the footer lists all the shops.
    footer = '<footer><a href="/ejendomsmaegler/aarhus" class="gtm-footer-shop-link"> Aarhus</a></footer>'
    return f"<html><body><h1>Hus</h1><img alt='Carport'>{shop}{scripts}{footer}</body></html>"
