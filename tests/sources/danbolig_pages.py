"""Invented answers with the structure that danbolig used on 26 December 2026."""

import json


def entry(number=1, **changes):
    """One home of danbolig's own in a result list."""
    home = {
        "address": f"Prøvevej {number}",
        "city": "Aarhus C",
        "zipCode": 8000,
        "type": "Villa",
        "isDanbolig": True,
        "isSold": False,
        "price": 2195000.0,
        "propertyId": f"055000{number:04}",
        "brokerId": "055",
        "url": f"/bolig/aarhus/8000/villa/055000{number:04}-055/",
        "factsDesktop": [
            {"name": "Price", "label": "Kontantpris", "value": "2.195.000 kr."},
            {"name": "LivingAreaM2", "label": "Boligareal", "value": "129 m&sup2;"},
            {"name": "Rooms", "label": "Rum", "value": "7 rum"},
            {"name": "EnergyLabel", "label": "Energimærke", "value": "D"},
        ],
    }
    return {"responseType": "property", "data": home | changes}


def foreign_entry(number=1, **changes):
    """One home of another agent, with a link that goes through Boligsiden."""
    return entry(
        number,
        isDanbolig=False,
        propertyId=f"902000{number:04}hom",
        brokerId="10013",
        url=f"https://www.boligsiden.dk/viderestillingekstern/{number}",
        **changes,
    )


PROMOTION = {"responseType": "promo", "data": {"heading": "Har du råd til denne bolig?"}}


def results(*entries, total=None):
    homes = [one for one in entries if one["responseType"] == "property"]
    return json.dumps({"totalCount": len(homes) if total is None else total, "data": list(entries)})


FACTS = {
    "Type": "Villa",
    "Energimærke": "D",
    "Byggeår": "1937",
    "Rum": "7",
    "Bad": "2",
    "Toilet": "3",
    "Plan": "2",
    "Boligareal": "129 m²",
    "Garage": "24 m²",
    "Carport": "18,5 m²",
    "Grundareal": "1.402 m²",
}
URL = "https://danbolig.dk/bolig/aarhus/8000/villa/0550000001-055/"

# The shop that handles the sale of the invented home. The employee card holds its data, and the page
# links the page of the shop.
SHOP_NUMBER = "055"
SHOP_NAME = "danbolig Prøveby"
SHOP_LINK = "https://danbolig.dk/ejendomsmaegler/praeveby/"


def employee_card(broker_id=SHOP_NUMBER, broker_name=SHOP_NAME, slug="praeveby"):
    """The card of the employee names the shop, its number and the slug of its page."""
    employee = {
        "address": "Prøvevej 1",
        "brokerId": broker_id,
        "brokerName": broker_name,
        "city": "Aarhus C",
        "email": "m@danbolig.dk",
        "name": "M. Mægler",
        "url": slug,
        "zipCode": "8000",
    }
    return f"<o-employee-card :employee='{json.dumps(employee)}'></o-employee-card>"


SHOP_CARD = employee_card()


def shop_page(name=SHOP_NAME, email="praeveby@danbolig.dk"):
    """The page of the shop, which holds the shop in its linked data."""
    shop = {
        "@type": "RealEstateAgent",
        "name": name,
        "email": email,
        "address": {"@type": "PostalAddress", "streetAddress": "Prøvevej 1"},
    }
    return f'<html><body><script type="application/ld+json">{json.dumps(shop)}</script></body></html>'


ECONOMY = {"Kontantpris": "2.195.000 kr.", "Ejerudgift": "2.841 kr."}


def _table(title, rows):
    body = "".join(f"<tr><td>{label}</td>\n<td>{value}</td></tr>" for label, value in rows.items())
    return f'<table><thead><tr>\n<th colspan="2">{title}</th></tr></thead><tbody>{body}</tbody></table>'


def _facilities(names):
    tags = "".join(f"<li>\n{name}\n</li>" for name in names)
    return f"<table><tr><th>Faciliteter</th></tr><tr><td colspan=2><ul>{tags}</ul></td></tr></table>"


def _picture(name, says):
    return {"description": says, "url": f"https://cdn.danbolig.dk/?image=/properties/{name}.jpg"}


# The attributes of these elements hold JSON, with quotes in the form of HTML.
PHOTOS = "".join(
    f"<{tag} {name}='{json.dumps(pictures)}'></{tag}>"
    for tag, name, pictures in (
        ("o-property-details", ":images", [_picture("one", "Terrasse"), _picture("two", "")]),
        ("o-property-details", ":images", []),
        (
            "o-property-floorplan",
            ":floorplan2d",
            [{"description": "Stueplan", "url": "https://danbolig.mindworking.eu/api/plan/true?deviceid=x"}],
        ),
    )
)


# Since December 2026: the attribute `:images` is empty, and the linked data has the photos, without captions.
GALLERY_PHOTOS = PHOTOS.replace(json.dumps([_picture("one", "Terrasse"), _picture("two", "")]), "[]")
GALLERY = [
    f"https://danbolig.mindworking.eu/api/mediaData/mediaDataMediaPurposeId/{name}/inline/true?deviceid=x"
    for name in ("one", "two")
]


def listing_page(
    facts=FACTS,
    economy=ECONOMY,
    text="Et <b>dejligt</b> hus.<br><br>Med garage &amp; have.",
    url=URL,
    facilities=(),
    photos=PHOTOS,
    gallery=(),
    shop=SHOP_CARD,
):
    blocks = [
        {"@type": ["product"], "description": text},
        {"@type": ["RealEstateListing"], "url": url, "datePosted": "2026-12-08T13:49:50"},
        {"@type": ["Residence"], "geo": {"latitude": "56.15", "longitude": "10.2"}},
    ]
    if gallery:
        media = [
            {"@type": "MediaObject", "contentUrl": one, "thumbnailUrl": f"{one}&width=700"} for one in gallery
        ]
        blocks.append({"@type": ["ImageGallery"], "url": url, "associatedMedia": media})
    scripts = "".join(f'<script type="application/ld+json">{json.dumps(block)}</script>' for block in blocks)
    tables = _table("Boligfakta", facts) + (_table("Økonomi", economy) if economy else "")
    tables += _facilities(facilities) if facilities else ""
    link = f'<link rel="canonical" href="{url}" />'
    return f"<html>{link}{scripts}{shop}{tables}{photos}</html>"
