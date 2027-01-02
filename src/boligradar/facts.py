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

from boligradar.model import (
    ELECTRICAL_STATE,
    DocumentKind,
    HomeType,
    Sentence,
    TextKey,
    sentence,
    unkeyed,
)

# Change it with each change to what we look for or to the form of the answer, so that results stay
# comparable. The model then reads every home again.
SCHEMA_VERSION = "3"


class FactKind(StrEnum):
    YES_NO = "yes_no"
    CATEGORY = "category"
    COUNT = "count"
    YEAR = "year"


_WITH_BUILDING = frozenset(one for one in HomeType if one.has_building)
_SHARED = frozenset(one for one in HomeType if one.is_shared)
_HOUSES = _WITH_BUILDING - _SHARED
# A cooperative home can be a terraced house with a garden.
_WITH_GARDEN = _HOUSES | {HomeType.COOPERATIVE_HOME}
_WITH_OWN_PLOT = _HOUSES | {HomeType.PLOT}


@dataclass(frozen=True)
class Option:
    """One value of a category."""

    value: str  # what the page shows and searches store
    meaning: str = ""  # for the model
    words: str = ""  # a pattern: the quote must have one of these words


@dataclass(frozen=True)
class Sight:
    """How a photo shows a fact."""

    ask: str  # what the model must decide from the photos
    captions: str = ""  # a pattern for the words of the agent under the photos that can show it
    needs_floor_plan: bool = False
    can_show_no: bool = False  # Most photos cannot: what they do not show can still be there.


@dataclass(frozen=True)
class FactType:
    key: str
    label: Sentence
    kind: FactKind
    ask: str  # what the model must decide
    # A pattern, because a real quote can be about something else: "4 værelser" is not 4 bedrooms.
    words: str = ""
    denied_by: str = ""  # What proves a "no", beside a word such as "ikke" or "without". A pattern too.
    options: tuple[Option, ...] = ()
    home_types: frozenset[HomeType] = field(default_factory=lambda: _WITH_BUILDING)
    in_photos: Sight | None = None  # None when no photo can show it
    in_text: bool = True  # whether we look for it in a text
    in_reports: tuple[DocumentKind, ...] = ()  # the kinds of report whose findings can support it
    is_own: bool = False  # whether the household asks it. Then `ask` is its question.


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
NEW_FOR = 5  # years. A room that is older is not "New".
# years. A room that was renewed more recently is rarely "Dated".
DATED_AFTER = 15
_STATES = (
    Option("New", f"looks as if it is at most {NEW_FOR} years old"),
    Option("Good", "older, but modern and well kept"),
    Option("Dated", "in the style of an earlier time, and whole"),
    Option("Worn", "damaged, stained or worn out"),
)
_GARDEN = r"have|grund|\bdam|\bsø|bæk|luftfoto|drone|terrasse"
_OUTSIDE = r"facade|ejendom|luftfoto|drone|udvendig|udefra|indkørsel|forside"


def _year(key: str, label: TextKey, part: str, words: str) -> FactType:
    return FactType(
        key,
        sentence(label),
        FactKind.YEAR,
        f"The year in which {part} replaced or fully renovated. Only a year that the text states in digits.",
        words,
    )


def _seen(
    key: str,
    label: TextKey,
    ask: str,
    options: tuple[Option, ...],
    captions: str = "",
    home_types: frozenset[HomeType] = _WITH_BUILDING,
    *,
    needs_floor_plan: bool = False,
    reports: tuple[DocumentKind, ...] = (),
) -> FactType:
    """A fact that we look for in the photos only."""
    sight = Sight(ask, captions, needs_floor_plan)
    return FactType(
        key,
        sentence(label),
        FactKind.CATEGORY,
        ask,
        options=options,
        home_types=home_types,
        in_photos=sight,
        in_text=False,
        in_reports=reports,
    )


FACTS: Mapping[str, FactType] = {
    one.key: one
    for one in [
        FactType(
            "condition",
            sentence(TextKey.FIELD_CONDITION),
            FactKind.CATEGORY,
            "The condition of the whole home, as the text, the photos and the reports show it. Praise "
            "alone, such as 'lovely', says nothing.",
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
            in_photos=Sight(
                "The condition of the whole home. Only if the photos show several rooms and they agree.",
                r"køkken|bad|stue|alrum",
                can_show_no=True,
            ),
            in_reports=(DocumentKind.CONDITION, DocumentKind.ELECTRICAL),
        ),
        _year("roof_year", TextKey.FIELD_ROOF_YEAR, "the roof was", r"\btag|roof"),
        _year("windows_year", TextKey.FIELD_WINDOWS_YEAR, "the windows were", r"vindue|ruder|window"),
        _year("kitchen_year", TextKey.FIELD_KITCHEN_YEAR, "the kitchen was", r"køkken|kitchen"),
        _year("bathroom_year", TextKey.FIELD_BATHROOM_YEAR, "a bathroom was", r"\bbad|badeværelse|bathroom"),
        FactType(
            "bedrooms",
            sentence(TextKey.FIELD_BEDROOMS),
            FactKind.COUNT,
            "The number of bedrooms. Rooms (værelser) in general are not bedrooms.",
            r"sove|børneværelse|bedroom",
            in_photos=Sight(
                "The number of bedrooms on the floor plans of all floors together. A room named værelse, "
                "vær., soveværelse or kammer counts. A stue, a kontor or a room without a name does not. "
                "First follow each stair on the plans. When one leads to a floor that no picture shows, a "
                "plan is missing, so give null. Also give null when you cannot read the names, or when the "
                "count does not fit the rooms that the listing states.",
                needs_floor_plan=True,
            ),
        ),
        FactType(
            "home_office",
            sentence(TextKey.FIELD_HOME_OFFICE),
            FactKind.YES_NO,
            "Whether a room is an office, or is offered as one.",
            r"kontor|arbejdsværelse|hjemmearbejd|office|study",
            in_photos=Sight(
                "Whether a floor plan names a room as an office (kontor), or a photo shows a room that is "
                "set up as one. A desk in a bedroom or a living room is not enough.",
                r"kontor|arbejdsværelse|værelse|plan",
            ),
        ),
        FactType(
            "guest_room",
            sentence(TextKey.FIELD_GUEST_ROOM),
            FactKind.YES_NO,
            "Whether a room or an annexe is for guests, or is offered for them.",
            r"gæst|guest",
        ),
        FactType(
            "open_kitchen",
            sentence(TextKey.FIELD_OPEN_KITCHEN),
            FactKind.YES_NO,
            "Whether the kitchen is open to a living or dining room.",
            r"køkken|kitchen",
            r"lukket|separat|adskilt|for sig|closed|separate",
            in_photos=Sight(
                "Whether the kitchen is open to a living or dining room. False only if a photo or the floor "
                "plan shows walls and a door around it.",
                r"køkken|alrum",
                can_show_no=True,
            ),
        ),
        FactType(
            "utility_room",
            sentence(TextKey.FIELD_UTILITY_ROOM),
            FactKind.YES_NO,
            "Whether there is a utility or laundry room (bryggers, vaskerum) in the home.",
            r"bryggers|vaskerum|grovkøkken|utility|laundry",
            in_photos=Sight(
                "Whether a floor plan names a utility room (bryggers), or a photo shows a room of its own "
                "for the laundry. A washing machine in a kitchen or a bathroom is not enough.",
                r"bryggers|vaskerum|plan",
            ),
        ),
        FactType(
            "on_one_floor",
            sentence(TextKey.FIELD_ON_ONE_FLOOR),
            FactKind.YES_NO,
            "Whether kitchen, bathroom, living room and all bedrooms are on one floor.",
            r"plan|etage|\bsal(en)?\b|førstesal|floor|niveau|level",
            r"[1-9]\. ?sal(en)?\b|(første|anden) ?sal|overetage|(to|tre|[23]|flere) (plan|etager|niveauer)"
            r"|first floor|upper floor|(two|three|several) (floors|levels)",
            in_photos=Sight(
                "Whether kitchen, bathroom, living room and all bedrooms are on one floor. False if they are "
                "on more floors. Null if the plans leave a floor out.",
                needs_floor_plan=True,
                can_show_no=True,
            ),
        ),
        FactType(
            "garden_direction",
            sentence(TextKey.FIELD_GARDEN_DIRECTION),
            FactKind.CATEGORY,
            "The direction that the garden or its terrace faces. Sunny alone says no direction.",
            r"have|terrasse|garden|gård|terrace",
            options=_DIRECTIONS,
            home_types=_WITH_GARDEN,
        ),
        FactType(
            "private_garden",
            sentence(TextKey.FIELD_PRIVATE_GARDEN),
            FactKind.YES_NO,
            "Whether others cannot look into the garden.",
            r"ugener|privat|indkig|indblik|lukket|secluded|private|overlooked",
            r"indkig|indblik|overlooked",
            home_types=_WITH_GARDEN,
            in_photos=Sight(
                "Whether hedges, walls or trees around the garden keep others from looking in.",
                r"have|terrasse|gård|luftfoto|drone",
            ),
        ),
        FactType(
            "unused_attic",
            sentence(TextKey.FIELD_UNUSED_ATTIC),
            FactKind.YES_NO,
            "Whether there is an attic that is not used as living space, but could be. Storage counts.",
            # "Udnyttet" is the opposite of "uudnyttet", and a model can miss that one letter.
            r"^(?!.*\budnyttet).*(\bloft|uudnyttet|tagetage|attic)",
            r"indrettet|converted",
            home_types=_HOUSES,
        ),
        FactType(
            "lake_on_plot",
            sentence(TextKey.FIELD_LAKE_ON_PLOT),
            FactKind.YES_NO,
            "Whether there is a lake or a pond on the plot of the home itself, such as a garden pond "
            "(havedam). Null if the lake or pond is near the home, belongs to the village (gadekær) or is "
            "shared. A pool, a hot tub and a bird bath are not ponds.",
            r"\bdam(men)?\b|(have|fiske|and|brand|guldfiske)dam|\bsø(en)?\b|vandhul|(have|spejl)bassin|pond|\blake",
            home_types=_WITH_OWN_PLOT,
            in_photos=Sight(
                "Whether a photo shows a pond or a lake in the garden of the home itself. Null if it can lie "
                "outside the garden, or if it can be a pool, a hot tub or a puddle.",
                _GARDEN,
            ),
        ),
        FactType(
            "stream_on_plot",
            sentence(TextKey.FIELD_STREAM_ON_PLOT),
            FactKind.YES_NO,
            "Whether a stream (bæk, å) runs through the plot of the home itself or along its edge. Null if "
            "the stream is only near the home.",
            r"\bbæk(ken)?\b|\bå(en)?\b|vandløb|stream|brook|creek",
            home_types=_WITH_OWN_PLOT,
            in_photos=Sight(
                "Whether a photo shows a stream in the garden of the home itself or along its edge. Null if "
                "it can lie outside the garden.",
                _GARDEN,
            ),
        ),
        FactType(
            "view",
            sentence(TextKey.FIELD_VIEW),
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
            home_types=frozenset(HomeType),
            in_photos=Sight(
                "What the home looks out on, seen from a window, a balcony or a terrace. A photo from the "
                "air or of the neighbourhood does not show it.",
                r"udsigt|altan|terrasse|stue",
            ),
        ),
        FactType(
            "balcony",
            sentence(TextKey.FIELD_BALCONY),
            FactKind.YES_NO,
            "Whether the apartment has a balcony or a terrace of its own.",
            r"altan|terrasse|balcon|terrace",
            home_types=_SHARED,
            in_photos=Sight(
                "Whether a photo from the home or the floor plan shows a balcony or terrace of its own.",
                r"altan|terrasse|plan",
            ),
        ),
        FactType(
            "balcony_direction",
            sentence(TextKey.FIELD_BALCONY_DIRECTION),
            FactKind.CATEGORY,
            "The direction that the balcony faces.",
            r"altan|terrasse|balcon|terrace",
            options=_DIRECTIONS,
            home_types=_SHARED,
        ),
        FactType(
            "has_lift",
            sentence(TextKey.FIELD_HAS_LIFT),
            FactKind.YES_NO,
            "Whether the building has a lift.",
            r"elevator|\blift",
            home_types=_SHARED,
        ),
        FactType(
            "without_liability",
            sentence(TextKey.FIELD_WITHOUT_LIABILITY),
            FactKind.YES_NO,
            "Whether the seller disclaims liability for faults (ansvarsfraskrivelse), as an estate of a dead "
            "person (dødsbo) or a bank often does.",
            r"ansvar|dødsbo|konkurs|liab|tvangs",
        ),
        FactType(
            "has_covered_parking",
            sentence(TextKey.FIELD_HAS_COVERED_PARKING),
            FactKind.YES_NO,
            "Whether the home has a garage or a carport. No only if the text says that there is none.",
            r"garage|carport|overdækket",
            in_photos=Sight(
                "Whether a photo or the plan shows a garage or a carport of the home.",
                rf"garage|carport|{_OUTSIDE}",
            ),
        ),
        _seen(
            "garage_placement",
            TextKey.FIELD_GARAGE_PLACEMENT,
            "Where the garage or the carport of the home stands.",
            (
                Option("Integrated", "inside the house"),
                Option("Attached", "shares a wall with the house"),
                Option("Freestanding", "stands alone"),
            ),
            rf"garage|carport|{_OUTSIDE}",
            _HOUSES,
        ),
        _seen(
            "kitchen_state",
            TextKey.FIELD_KITCHEN_STATE,
            "How the kitchen looks, as the text, the photos and the reports show it.",
            _STATES,
            r"køkken|alrum",
            reports=(DocumentKind.CONDITION,),
        ),
        _seen(
            "bathroom_state",
            TextKey.FIELD_BATHROOM_STATE,
            "How the bathroom looks, as the text, the photos and the reports show it. With several, the "
            "worst one.",
            _STATES,
            r"\bbad|toilet",
            reports=(DocumentKind.CONDITION,),
        ),
        _seen(
            "floor_covering",
            TextKey.FIELD_FLOOR_COVERING,
            "What covers most floors of the living rooms and bedrooms. Kitchens, bathrooms, basements and "
            "loose rugs do not count. Null if the photos show fewer than two such rooms.",
            (
                Option("Wood", "planks, parquet or another floor of real wood"),
                Option("Tiles or stone", "tiles, stone, terrazzo or concrete"),
                Option("Laminate or vinyl", "a printed pattern, or linoleum"),
                Option("Carpet", "carpet from wall to wall"),
            ),
            r"stue|værelse|alrum",
        ),
        _seen(
            "finish",
            TextKey.FIELD_FINISH,
            "The quality of the materials and the work in the kitchen, the bathrooms and the rooms together, "
            "whatever their age. Judge what is fixed: cabinets, worktops, tiles, floors, doors and lamps in "
            "the ceiling. Furniture and the light in the photo do not count. Null if the rooms do not agree.",
            (
                Option("High", "materials such as stone, solid wood or built-in cabinets, and exact joints"),
                Option("Normal", "the usual materials of a kitchen or bathroom chain, put in well"),
                Option("Simple", "the cheapest materials, or visible pipes, gaps and patches"),
            ),
            r"køkken|bad|alrum|stue",
        ),
        _seen(
            "roof_state",
            TextKey.FIELD_ROOF_STATE,
            "How the covering of the roof looks, as the text, the photos and the reports show it. Null "
            "unless a photo shows it from near.",
            (
                Option("Good", "even, and without moss or repairs"),
                Option("Worn", "moss, broken tiles, repairs or an uneven surface"),
            ),
            rf"\btag|{_OUTSIDE}",
            _HOUSES,
            reports=(DocumentKind.CONDITION,),
        ),
        _seen(
            "daylight",
            TextKey.FIELD_DAYLIGHT,
            "How much daylight the living rooms get. Judge the size and the number of the windows, because "
            "agents make photos brighter.",
            (
                Option("Much", "large windows, or windows on two sides"),
                Option("Normal", "windows of a usual size"),
                Option("Little", "small or few windows"),
            ),
            r"stue|alrum|spise",
        ),
        _seen(
            "bedroom_layout",
            TextKey.FIELD_BEDROOM_LAYOUT,
            "Where the bedrooms are.",
            (
                Option("Together", "all on one floor, beside each other or on one hall"),
                Option("Apart on one floor", "on one floor, with other rooms between them"),
                Option("On several floors"),
            ),
            needs_floor_plan=True,
        ),
        FactType(
            ELECTRICAL_STATE,
            sentence(TextKey.FIELD_ELECTRICAL_STATE),
            FactKind.CATEGORY,
            "The state of the electrical installations, which only the electrical report states. Code sets "
            "it from the graded findings of the report, not the model.",
            options=(
                Option("Risk of fire or shock", "a finding with one of the most serious grades"),
                Option("Remarks", "findings to examine, unlawful ones, or of the old serious scale"),
                Option("No remarks", "the report states none, and every page of it is read"),
            ),
            home_types=_WITH_BUILDING,
            in_text=False,
        ),
    ]
}


def own_fact(name: str, question: str) -> FactType:
    """A question of the household. The same question has the same key everywhere."""
    text = " ".join(question.split())
    key = f"own_{hashlib.sha256(text.casefold().encode()).hexdigest()[:10]}"
    every = frozenset(HomeType)
    return FactType(
        key, unkeyed(name), FactKind.YES_NO, text, home_types=every, in_photos=Sight(text), is_own=True
    )


def text_facts(home_type: HomeType, facts: Mapping[str, FactType] = FACTS) -> dict[str, FactType]:
    """What we look for in the text about a home of this type."""
    return {key: one for key, one in facts.items() if home_type in one.home_types and one.in_text}


def photo_facts(home_type: HomeType, facts: Mapping[str, FactType] = FACTS) -> dict[str, Sight]:
    """What we look for in the photos of a home of this type."""
    return {
        key: one.in_photos
        for key, one in facts.items()
        if home_type in one.home_types and one.in_photos is not None
    }


def home_facts(home_type: HomeType, facts: Mapping[str, FactType] = FACTS) -> dict[str, FactType]:
    """What one reading of a home of this type asks: every fact that a text, a photo or the household can
    answer. A fact that only a report states, such as the electrical state, is set by code instead."""
    return {
        key: one
        for key, one in facts.items()
        if home_type in one.home_types and (one.in_text or one.in_photos is not None)
    }


def fits(fact: FactType, value: object) -> bool:
    """Whether the fact can have this value."""
    match fact.kind:
        case FactKind.YES_NO:
            return isinstance(value, bool)
        case FactKind.CATEGORY:
            return value in [option.value for option in fact.options]
        case FactKind.COUNT | FactKind.YEAR:
            return isinstance(value, int) and not isinstance(value, bool) and value >= 0
