"""Invented pages with the structure that the sites of Mindworking had on 27 December 2026."""

import json
from typing import Any

from tests.sources.home_pages import replaced

CASE = "12340000567"
MEDIA = "https://agent.mindworking.eu/api/mediaData"


def link(site, case=CASE):
    return f"{site}/sag/{case}/proevevej-7a-8000-aarhus-c/"


def listing_page(**parts):
    """`parts` replaces values of the case, by name."""
    data: dict[str, Any] = {
        "caseNumber": CASE,
        "address": "Prøvevej 7A",
        "zipCode": 8000,
        "city": "Aarhus C",
        "areaLiving": 129,
        "areaGround": 1402,
        "areaGarage": 18,
        "areaCarport": 0,
        "yearBuilt": 1937,
        "yearRebuilt": 1998,
        "energyMark": "A2015",
        "rooms": 7,
        "roomsBath": 2,
        "roomsToilet": 3,
        "floors": 2,
        "hasElevator": 0,
        "priceSale": 2_195_000,
        "priceHousingSubsidy": 9999.5,
        "ownerSpendingPerMonth": 2841.52,
        "isSold": False,
        "departmentId": 1234,
        "latitude": 56.15,
        "longitude": 10.2,
        "firstListingDate": "2026-12-08",
        "websiteHeadline": "Hus med have ",
        "imagesDefault": [{"url": f"{MEDIA}/one?ref=web", "description": "Køkken"}],
        "imagesPlan": [{"url": f"{MEDIA}/plan?ref=web", "description": "Plantegning"}],
        "descriptionHtml": "<p>Taget er <b>nyt</b>.<br></p>",
    }
    case = json.dumps(replaced(data, parts), ensure_ascii=False)
    scripts = ('var translationsParsed = {"a": 1};', f"var caseData={case};var x=1;")
    return "<html>" + "".join(f"<script>{script}</script>" for script in scripts)
