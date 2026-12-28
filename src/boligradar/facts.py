"""The facts that a model looks for in the words and the photos of a listing.

To add a fact, add an entry to `FACTS`. It then has a place in the question to the model, a check, and a field
with the same key that a search can use.
A fact is never a price, an area, a build year, a distance or a cost.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from boligradar.model import HomeType

# Change it with each change to `FACTS` or to the form of the answer, so that results stay comparable.
SCHEMA_VERSION = "1"


class FactKind(StrEnum):
    YES_NO = "yes_no"
    CATEGORY = "category"
    COUNT = "count"
    YEAR = "year"


@dataclass(frozen=True)
class Option:
    """One value of a category."""

    value: str  # what the page shows and searches store
    meaning: str = ""  # for the model
    words: str = ""  # a pattern: the quote must have one of these words


@dataclass(frozen=True)
class FactType:
    key: str
    label: str
    kind: FactKind
    ask: str  # what the model must decide
    # A pattern, because a real quote can be about something else: "4 værelser" is not 4 bedrooms.
    words: str = ""
    denied_by: str = ""  # What proves a "no", beside a word such as "ikke" or "without". A pattern too.
    options: tuple[Option, ...] = ()
    home_types: frozenset[HomeType] = field(default_factory=lambda: frozenset(HomeType))
    in_photos: bool = False  # whether a photo can show it
    is_own: bool = False  # whether the household asks it. Then `ask` is its question.


_HOUSES = frozenset({HomeType.HOUSE, HomeType.TERRACED_HOUSE})
_APARTMENTS = frozenset({HomeType.APARTMENT})
_DIRECTIONS = (
    Option("North", words=r"\bnord(?!øst|vest)|\bnorth(?!-?(east|west))"),
    Option("North-east", words=r"nord-?øst|north-?east"),
    Option("East", words=r"(?<!nord)(?<!nord-)(?<!syd)(?<!syd-)øst|(?<!north)(?<!south)(?<!-)\beast"),
    Option("South-east", words=r"syd-?øst|south-?east"),
    Option("South", words=r"\bsyd(?!-?(øst|vest))|\bsouth(?!-?(east|west))"),
    Option("South-west", words=r"syd-?vest|south-?west"),
    Option("West", words=r"(?<!nord)(?<!nord-)(?<!syd)(?<!syd-)vest|(?<!north)(?<!south)(?<!-)\bwest"),
    Option("North-west", words=r"nord-?vest|north-?west"),
)


def _year(key: str, label: str, part: str, words: str) -> FactType:
    return FactType(
        key,
        label,
        FactKind.YEAR,
        f"The year in which {part} replaced or fully renovated. Only a year that the text states in digits.",
        words,
    )


FACTS: Mapping[str, FactType] = {
    one.key: one
    for one in [
        FactType(
            "condition",
            "Overall condition",
            FactKind.CATEGORY,
            "The condition of the whole home, as the text describes it. Praise alone, such as 'lovely', "
            "says nothing.",
            options=(
                Option(
                    "New",
                    "built in the last years",
                    r"nybyg|nyopfør|som nyt?\b|helt nyt?\b|\bnyt? (hus|villa|bolig|rækkehus|lejlighed)"
                    r"|opført i 20[12]\d|built in 20[12]\d|brand new|new(ly)?[- ]buil",
                ),
                Option(
                    "Renovated",
                    "fully renovated or modernised",
                    r"renover|renovat|modernis|moderniz|istandsat|istandsæt|ombyg|refurbish",
                ),
                Option(
                    "Maintained",
                    "well kept, or in good condition",
                    r"vedligehold|velhold|velplej|passet|stand\b|indflytningsklar|maintained|kept|condition",
                ),
                Option(
                    "Dated",
                    "sound, but old kitchen, bathroom or surfaces",
                    r"ældre|gammel|gamle|original|oprindelig|tidssvarende|slidt|trænger|dated|\bold\b|worn",
                ),
                Option(
                    "Needs work",
                    "a renovation is needed, or it is offered as a project",
                    r"renover|renovat|modernis|moderniz|istandsæt|håndværker|projekt|project|opdater|update"
                    r"|trænger|kærlig hånd|needs",
                ),
            ),
            in_photos=True,
        ),
        _year("roof_year", "Roof replaced", "the roof was", r"\btag|roof"),
        _year("windows_year", "Windows replaced", "the windows were", r"vindue|ruder|window"),
        _year("kitchen_year", "Kitchen renewed", "the kitchen was", r"køkken|kitchen"),
        _year("bathroom_year", "Bathroom renewed", "a bathroom was", r"\bbad|badeværelse|bathroom"),
        FactType(
            "bedrooms",
            "Bedrooms",
            FactKind.COUNT,
            "The number of bedrooms. Rooms (værelser) in general are not bedrooms.",
            r"sove|børneværelse|bedroom",
        ),
        FactType(
            "home_office",
            "Home office",
            FactKind.YES_NO,
            "Whether a room is an office, or is offered as one.",
            r"kontor|arbejdsværelse|hjemmearbejd|office|study",
        ),
        FactType(
            "guest_room",
            "Guest room",
            FactKind.YES_NO,
            "Whether a room or an annexe is for guests, or is offered for them.",
            r"gæst|guest",
        ),
        FactType(
            "open_kitchen",
            "Open kitchen",
            FactKind.YES_NO,
            "Whether the kitchen is open to a living or dining room.",
            r"køkken|kitchen",
            r"lukket|separat|adskilt|for sig|closed|separate",
            in_photos=True,
        ),
        FactType(
            "utility_room",
            "Utility room",
            FactKind.YES_NO,
            "Whether there is a utility or laundry room (bryggers, vaskerum) in the home.",
            r"bryggers|vaskerum|grovkøkken|utility|laundry",
        ),
        FactType(
            "on_one_floor",
            "Everything on one floor",
            FactKind.YES_NO,
            "Whether kitchen, bathroom, living room and all bedrooms are on one floor.",
            r"plan|etage|\bsal\b|floor|niveau|level",
            r"[1-9]\. ?sal|(første|anden) sal|overetage|(to|tre|[23]|flere) (plan|etager|niveauer)"
            r"|first floor|upper floor|(two|three|several) (floors|levels)",
        ),
        FactType(
            "garden_direction",
            "Garden faces",
            FactKind.CATEGORY,
            "The direction that the garden or its terrace faces. Sunny alone says no direction.",
            r"have|terrasse|garden|gård|terrace",
            options=_DIRECTIONS,
            home_types=_HOUSES,
        ),
        FactType(
            "private_garden",
            "Private garden",
            FactKind.YES_NO,
            "Whether others cannot look into the garden.",
            r"ugener|privat|indkig|indblik|lukket|secluded|private|overlooked",
            r"indkig|indblik|overlooked",
            home_types=_HOUSES,
            in_photos=True,
        ),
        FactType(
            "unused_attic",
            "Unused attic",
            FactKind.YES_NO,
            "Whether there is an attic that is not used as living space, but could be. Storage counts.",
            r"\bloft|uudnyttet|tagetage|attic",
            r"(?<!u)udnyttet|indrettet|converted",
            home_types=_HOUSES,
        ),
        FactType(
            "view",
            "View",
            FactKind.CATEGORY,
            "What the home looks out on, if the text calls it a view.",
            options=(
                Option("Water", "the sea, a fjord or a lake", r"vand|hav|fjord|sø|bugt|sea|lake|water"),
                Option(
                    "Nature",
                    "a forest, a park or fields",
                    r"natur|skov|park(?!er)|\bmark(er|en)?\b|\beng|ådal|grøn|nature|forest|field|green|meadow",
                ),
                Option(
                    "Town",
                    "over the roofs or the streets of a town",
                    r"\bby(en|ens)?\b|\btag(e|ene)?\b|gade|city|town|street|roof",
                ),
            ),
            words=r"udsigt|kig|udsyn|view",
            in_photos=True,
        ),
        FactType(
            "balcony",
            "Balcony",
            FactKind.YES_NO,
            "Whether the apartment has a balcony or a terrace of its own.",
            r"altan|terrasse|balcon|terrace",
            home_types=_APARTMENTS,
            in_photos=True,
        ),
        FactType(
            "balcony_direction",
            "Balcony faces",
            FactKind.CATEGORY,
            "The direction that the balcony faces.",
            r"altan|terrasse|balcon|terrace",
            options=_DIRECTIONS,
            home_types=_APARTMENTS,
        ),
        FactType(
            "has_lift",
            "Lift",
            FactKind.YES_NO,
            "Whether the building has a lift.",
            r"elevator|\blift",
            home_types=_APARTMENTS,
        ),
        FactType(
            "without_liability",
            "Seller takes no liability",
            FactKind.YES_NO,
            "Whether the seller disclaims liability for faults (ansvarsfraskrivelse), as an estate of a dead "
            "person (dødsbo) or a bank often does.",
            r"ansvar|dødsbo|konkurs|liab|tvangs",
        ),
        FactType(
            "has_covered_parking",
            "Garage or carport",
            FactKind.YES_NO,
            "Whether the home has a garage or a carport. No only if the text says that there is none.",
            r"garage|carport|overdækket",
            in_photos=True,
        ),
    ]
}


def own_fact(name: str, question: str) -> FactType:
    """A question of the household. The same question has the same key everywhere."""
    text = " ".join(question.split())
    key = f"own_{hashlib.sha256(text.casefold().encode()).hexdigest()[:10]}"
    return FactType(key, name, FactKind.YES_NO, text, in_photos=True, is_own=True)


def facts_for(home_type: HomeType, facts: Mapping[str, FactType] = FACTS) -> dict[str, FactType]:
    return {key: one for key, one in facts.items() if home_type in one.home_types}


def fits(fact: FactType, value: object) -> bool:
    """Whether the fact can have this value."""
    match fact.kind:
        case FactKind.YES_NO:
            return isinstance(value, bool)
        case FactKind.CATEGORY:
            return value in [option.value for option in fact.options]
        case FactKind.COUNT | FactKind.YEAR:
            return isinstance(value, int) and not isinstance(value, bool) and value >= 0
