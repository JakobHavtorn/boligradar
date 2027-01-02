"""Invented pages with the structure that home used on 26 December 2026."""

import json
from typing import Any

CASE = "1230004567"
MEDIA = "https://home.mindworking.eu/api/mediaData"
LINK = f"https://home.dk/salg/huse-villaer/proevevej-7a-8000-aarhus-c/sag-{CASE}/"


def money(amount):
    return {"amount": amount, "displayValue": f"{amount} kr."}


def case(number=CASE, **parts):
    """The data of one case. `parts` replaces values, by path with "__" between the names."""
    data: dict[str, Any] = {
        "id": number,
        "offer": {
            "cashPrice": money(2_195_000),
            "technicalPrice": money(0),
            "ownerCostsTotalMonthlyAmount": money(2841),
        },
        "address": {
            "full": "Prøvevej 7A, 8000 Aarhus C",
            "postalCode": "8000",
            "city": "Aarhus C",
            "road": "Prøvevej",
            "houseNumber": "7A",
            "floor": None,
            "doorLocation": None,
            "latitude": 56.15,
            "longitude": 10.2,
        },
        "isUnderSale": False,
        "isSold": False,
        "stats": {
            "energyLabel": "D",
            "plotArea": 1402,
            "floorArea": 129,
            "basementArea": 0,
            "rooms": 7,
            "bathrooms": 2,
            "yearBuilt": "1937-01-01T00:00:00",
            "yearRenovated": "1965-01-01T00:00:00",
            "floors": 2,
            "hasGarage": None,
            "garageArea": None,
            "carportArea": 25,
            "hasElevator": None,
        },
        "salesPresentationDescription": "<p>Et <b>dejligt</b> hus.</p><div>Med garage &amp; have.</div>",
        "salesPresentationOtherConditions": None,
        "listingDate": "2026-12-08T13:49:50.4377225Z",
        "subHeadline": None,
        "headline": "Hus med have",
        "presentationMedia": [
            {"url": f"{MEDIA}/one?x=1", "description": "Køkken", "mediaType": "Billede"},
            {"url": f"{MEDIA}/film", "description": "", "mediaType": "Video"},
        ],
        "floorPlanMedia": [{"url": f"{MEDIA}/plan", "description": "", "mediaType": "Plantegning"}],
    }
    return replaced(data, parts)


def replaced(data, parts):
    for path, value in parts.items():
        *outer, name = path.split("__")
        place = data
        for one in outer:
            place = place[one]
        if value is MISSING:
            del place[name]
        else:
            place[name] = value
    return data


MISSING = object()


def flatten(value):
    """Nuxt's format: a flat list, in which each inner value is the position of the real value."""
    values: list[Any] = []

    def add(one):
        at = len(values)
        values.append(None)
        if isinstance(one, dict):
            values[at] = {name: add(inner) for name, inner in one.items()}
        elif isinstance(one, list):
            values[at] = [add(inner) for inner in one]
        else:
            values[at] = one
        return at

    # The outer object and the data have a wrapper, which names its kind and the position of its value.
    values += [["ShallowReactive", 1], {"data": 2}, ["ShallowReactive", 3]]
    add(value)
    return values


# The linked data names the shop that handles the sale, and links the page of the shop.
SHOP_BRANCH_CODE = "123"  # the branchCode of the invented shop, as on the pages of home
SHOP_LINK = f"https://home.dk/maegler/praeveby-{SHOP_BRANCH_CODE}/"


def shop_data():
    """The linked data of a listing page, which holds the shop as the seller of the home."""
    home = {
        "@type": "RealEstateListing",
        "offers": {
            "@type": "Offer",
            "seller": {
                "@type": "RealEstateAgent",
                "branchCode": SHOP_BRANCH_CODE,
                "name": "home Prøveby",
                "url": SHOP_LINK,
            },
        },
    }
    return json.dumps({"@context": "https://schema.org", "@graph": [home]})


SHOP = f'<script type="application/ld+json">{shop_data()}</script>'


def shop_page(email="praeveby@home.dk"):
    """The page of the shop, which states its name and its own address."""
    shop = {
        "@type": "RealEstateAgent",
        "branchCode": SHOP_BRANCH_CODE,
        "name": "home Prøveby",
        "contactPoint": {"@type": "ContactPoint", "email": email},
    }
    data = json.dumps({"@context": "https://schema.org", "@graph": [{"@type": "WebPage"}, shop]})
    return f'<html><body><script type="application/ld+json">{data}</script></body></html>'


def listing_page(data=None, name=f"case-{CASE}", shop=SHOP):
    values = flatten({name: case() if data is None else data, "menu": ["Køb", "Sælg"]})
    script = f'<script type="application/json" id="__NUXT_DATA__">{json.dumps(values)}</script>'
    return f"<html><body><h1>Hus</h1>{shop}{script}</body></html>"


def sitemap(*links):
    entries = "".join(f"<url><loc>{link}</loc><lastmod>2026-12-22</lastmod></url>" for link in links)
    return f'<urlset xmlns="https://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>'


def result(number=CASE, street="Prøvevej 7A", postcode="8000", city="Aarhus C", **parts):
    """One home on a result page. `parts` replaces values, by path with "__" between the names."""
    data: dict[str, Any] = {
        "id": number,
        "address": {
            "full": f"{street}, {postcode} {city}",
            "postalCode": postcode,
            "city": city,
            "latitude": 56.15,
            "longitude": 10.2,
            "road": "Prøvevej",
        },
        "type": "Villa",
        "stats": {"floorArea": 129, "plotArea": 1402, "floorAreaTotal": None},
        "offer": {"price": money(2_195_000), "rentPerMonth": money(0)},
        "url": f"salg/huse-villaer/proevevej-7a-8000-aarhus-c/sag-{number}/",
        "isExternal": False,
        "isBusinessCase": False,
        "isRentalCase": False,
        "isPlot": False,
        "isComingSoon": False,
    }
    return replaced(data, parts)


def foreign(number, street, **parts):
    """A home that another agent sells."""
    link = f"https://www.boligsiden.example/{number}"
    return result(number, street, **{"isExternal": True, "url": link} | parts)


def result_page(*homes, total=None, has_next=False):
    data = {"total": len(homes) if total is None else total, "hasNextPage": has_next, "results": list(homes)}
    values = flatten({"case-catalog-content-/til-salg/": {"views": None}, "case-catalog-search-p-1": data})
    return f'<html><script id="__NUXT_DATA__">{json.dumps(values)}</script></html>'
