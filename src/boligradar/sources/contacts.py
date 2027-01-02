"""The general contact address of each agent, from the contact page of its site.

Each address was looked up by hand; no program reads these pages. A new reader adds its agent to the
table, so that the page of a home can draft an email to whoever sells it. The address belongs to the
agent, not to a listing: one agent has one address, also when it sells many homes.
"""

from __future__ import annotations

from datetime import date
from typing import NamedTuple


class AgentContact(NamedTuple):
    """What we found when we looked for the agent's general contact address."""

    address: str | None  # None when no general address was findable; `result` says why
    page: str  # the page of the agent's site that we checked
    checked: date
    result: str  # what the page states, or why it states no general address


# Looked up by hand on each contact page. Keep only a general address of the business, never the
# address of a person. A chain has one central address; the subject and the body of a draft name the
# home and the case number, so that the chain can pass the email on to the shop.
CONTACTS: dict[str, AgentContact] = {
    "home": AgentContact(
        "homeas@home.dk",
        "https://home.dk/om-home/fakta-om-home",
        date(2027, 1, 2),
        'The site has no page of its own for contact. This page under "Om home" says: '
        '"skrive en mail til os på homeas@home.dk".',
    ),
    "Nybolig": AgentContact(
        "nyboligpost@nykredit.dk",
        "https://www.nybolig.dk/om-nybolig",
        date(2027, 1, 2),
        'The site has no "Kontakt" page. This page says: "Hvis du har brug for at få fat på '
        'Nyboligs hovedkontor, kan du skrive til os på nyboligpost@nykredit.dk".',
    ),
    "danbolig": AgentContact(
        "hovedkontor@danbolig.dk",
        "https://danbolig.dk/kontakt",
        date(2027, 1, 2),
        'The page links "Kontakt danboligs hovedkontor" to this address.',
    ),
    "EDC": AgentContact(
        "edc@edc.dk",
        "https://www.edc.dk/om-edc/kontakt-os/",
        date(2027, 1, 2),
        'The page names this address of the chain office: "Kædekontor ... E-mail: edc@edc.dk".',
    ),
    "LokalBolig": AgentContact(
        "lokalbolig@lokalbolig.dk",
        "https://www.lokalbolig.dk/om-os",
        date(2027, 1, 2),
        'The site has no "Kontakt" page. This page names the address of the head office: '
        '"LokalBolig A/S (Hovedkontor) ... lokalbolig@lokalbolig.dk".',
    ),
    "Estate": AgentContact(
        "emarketing@nykredit.dk",
        "https://www.estate.dk",
        date(2027, 1, 2),
        'The site has no "Kontakt" page. The footer of every page links "Send en mail til Estate" '
        "to this address, the only general one that the site states.",
    ),
    "RealMæglerne": AgentContact(
        "info@mailreal.dk",
        "https://www.realmaeglerne.dk/realmaeglerne/kontakt",
        date(2027, 1, 2),
        'The page names this address of the chain office: "RealMæglerne A/S ... Mail: info@mailreal.dk".',
    ),
    "&Living": AgentContact(
        "andliving@andliving.dk",
        "https://andliving.dk/kontakt/",
        date(2027, 1, 2),
        "The page names this address beside the telephone number of the business. "
        "It is the only general one.",
    ),
    "Bjørn & Byskov": AgentContact(
        "email@bjornbyskov.dk",
        "https://bjornbyskov.dk/kontakt/",
        date(2027, 1, 2),
        "The page names this address beside the telephone number of the business. "
        "All its other addresses belong to named employees.",
    ),
    "Nonbo & Eland": AgentContact(
        "info@nonbo-eland.dk",
        "https://www.nonbo-eland.dk/kontakt/",
        date(2027, 1, 2),
        "The page names this general address. All its other addresses belong to named employees.",
    ),
    "Lokalt Liebhaveri": AgentContact(
        "info@lokaltliebhaveri.dk",
        "https://lokaltliebhaveri.dk/kontakt/",
        date(2027, 1, 2),
        "The page names this general address. All its other addresses belong to named employees.",
    ),
    "Lilienhoff": AgentContact(
        "kontakt@lilienhoff.dk",
        "https://www.lilienhoff.dk/kontakt/",
        date(2027, 1, 2),
        'The page names this address under "Kontakt": "Email: kontakt@lilienhoff.dk". It is the only one.',
    ),
    "Byens Bolig": AgentContact(
        "info@byens-bolig.dk",
        "https://www.byens-bolig.dk/kontakt",
        date(2027, 1, 2),
        "The page names this general address. All its other addresses belong to named employees.",
    ),
    "Gravelstone": AgentContact(
        "mail@gravelstone.dk",
        "https://www.gravelstone.dk/kontakt-os/",
        date(2027, 1, 2),
        'The page names this address of the business: "E-mail: mail@gravelstone.dk".',
    ),
}


def contact_email(agent: str | None) -> str | None:
    """The general contact address of the agent that sells a home. None when we know none."""
    found = CONTACTS.get(agent or "")
    return found.address if found else None
