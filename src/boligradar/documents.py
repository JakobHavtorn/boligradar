"""The kinds of documents that the user can add to a home, and what a model looks for in them.

The grades are those of the report itself. The two reports use the same colours for different things.
https://erhvervsstyrelsen.dk/vejledning-haandbog-for-autoriserede-elinstallatoervirksomheder-der-udarbejder-elinstallationsrapporter
"""

from __future__ import annotations

from typing import NamedTuple

from boligradar.model import DocumentKind, Language


class Grade(NamedTuple):
    value: str  # what the model answers, and what we store
    label: str
    meaning: str
    words: str  # a pattern for normalised text that states the grade
    is_most_serious: bool = False

    @property
    def is_code(self) -> bool:
        """Whether it is of the scale before October 2020, which has codes such as K3."""
        return self.value.startswith("K") or self.value == "UN"


class Topic(NamedTuple):
    """Something that a document can have a rule or a decision about."""

    label: str  # in English
    danish: str  # the label in Danish, which a remark names in Danish
    ask: str


def label_of(topic: Topic, language: Language | None) -> str:
    """The topic's label in the chosen language: the Danish one, or English without a choice."""
    return topic.danish if language is Language.DANISH else topic.label


class DocumentType(NamedTuple):
    kind: DocumentKind
    label: str
    danish: str  # the name that stands on the paper
    ask: str  # what the model looks for
    advice: str  # the kind of advice that this is not
    grades: tuple[Grade, ...] = ()  # in the order in which a buyer must look at them
    topics: tuple[Topic, ...] = ()  # Without topics, a finding is about any part of the home.

    def grade(self, value: str | None) -> Grade | None:
        return next((one for one in self.grades if one.value == value), None)


def _word(pattern: str) -> str:
    return rf"(?<!\w)(?:{pattern})(?!\w)"


def _colour(pattern: str) -> str:
    """The colour as a grade. A brick can be red too, so it stands alone or beside a word for a grade."""
    beside = "karakter|skade|vurdering|farve|kode|mærk|fejl|risiko"
    return (
        rf"^{pattern}\W*$|(?<!\w)(?:{beside})\w*\W{{1,3}}(?:er )?{pattern}(?!\w)"
        rf"|(?<!\w){pattern}\W{{1,3}}(?:\w+ )?(?:{beside})"
    )


def _code(code: str) -> str:
    return rf"(?<!\w)k ?{code}(?!\w)"


_LOOK_INTO = _word("un") + "|undersøges nærmere"
_CONDITION = (
    Grade("Red", "Red: critical", "kritisk skade", _colour("rød[te]?") + "|kritisk", True),
    Grade("Yellow", "Yellow: serious", "alvorlig skade", _colour("gule?") + "|(?<!mindre )alvorlig"),
    Grade("Black", "Black: possible damage", "mulig skade", _colour("sorte?") + "|mulige? skade"),
    Grade("Grey", "Grey: less serious", "mindre alvorlig skade", _colour("gråt?") + "|mindre alvorlig"),
    Grade("K3", "K3: critical", "old scale: kritisk skade", _code("3"), True),
    Grade("K2", "K2: serious", "old scale: alvorlig skade", _code("2")),
    Grade("UN", "UN: look into it", "old scale: bør undersøges nærmere", _LOOK_INTO),
    Grade("K1", "K1: less serious", "old scale: mindre alvorlig skade", _code("1")),
    Grade("K0", "K0: only looks", "old scale: kosmetisk skade", _code("[0o]")),
)
_ELECTRICAL = (
    Grade(
        "Fire",
        "Red: risk of fire",
        "red: risiko for brand",
        _word("brand(?:fare|risiko)?") + "|" + _colour("rød[te]?"),
        True,
    ),
    Grade(
        "Shock",
        "Yellow: risk of a shock",
        "yellow: risiko for stød",
        _word("stød(?:fare|risiko)?") + "|" + _colour("gule?"),
        True,
    ),
    Grade("Examine", "Black: look into it", "black with a question mark: undersøges nærmere", _LOOK_INTO),
    Grade(
        "Unlawful",
        "Black: unlawful",
        "black with a stroke: ulovlig installation, without one of the risks",
        "ulovlig(?!.*(?:risiko|stød|brand))",
    ),
    Grade("K3", "K3: critical", "old scale: K3", _code("3"), True),
    Grade("K2", "K2: serious", "old scale: K2", _code("2")),
    Grade("K1", "K1: less serious", "old scale: K1", _code("1")),
)

_PLAN = (
    Topic(
        "Share of the plot",
        "Bebyggelsesprocent",
        "bebyggelsesprocent: how much floor area the plan allows on a plot",
    ),
    Topic("Floors", "Etager", "the most floors that a home may have"),
    Topic("Height", "Højde", "the greatest height of a home"),
    Topic("Roof", "Tag", "rules about the roof: material, colour, slope, dormers, solar panels"),
    Topic(
        "Outer walls and windows",
        "Ydervægge og vinduer",
        "rules about facades, colours and windows, also for an old home",
    ),
    Topic("Fences and hedges", "Hegn og hække", "rules about hegn, hedges and walls to neighbours and roads"),
    Topic(
        "Garages, carports and sheds",
        "Garager, carporte og skure",
        "where they may stand, how large and how high they may be",
    ),
    Topic("Parking", "Parkering", "how many places each home must have, and where"),
    Topic(
        "Living all year",
        "Bolig hele året",
        "whether people may or must live there all year, or only in holidays",
    ),
    Topic("Use", "Anvendelse", "what the home may be used for, such as a business at home or letting"),
    Topic(
        "Owners' association",
        "Grundejerforening",
        "the duty to be a member, and what the members must pay for or keep up",
    ),
)
_ASSOCIATION = (
    Topic(
        "Shared debt", "Fælles gæld", "loans of the association, and what falls on this home or on each share"
    ),
    Topic(
        "Planned works",
        "Planlagte arbejder",
        "works that are decided, proposed or needed, such as a new roof or new pipes",
    ),
    Topic(
        "Rise in the fees",
        "Stigning i udgifterne",
        "a rise that is decided, proposed or expected, and extra payments",
    ),
    Topic(
        "Economy",
        "Økonomi",
        "a deficit, few savings, members who do not pay, or a remark of the accountant",
    ),
    Topic("Pets", "Kæledyr", "rules about keeping animals"),
    Topic("Letting", "Udlejning", "rules about letting the home or a room"),
    Topic(
        "Changes to the home", "Ændringer af boligen", "rules about rebuilding, bathrooms, kitchens and walls"
    ),
    Topic(
        "Disputes and damage",
        "Twister og skader",
        "a court case, a complaint, damp, mould or damage in the building",
    ),
)
_ENERGY = (
    Topic(
        "Proposal",
        "Forslag",
        "a proposal to save energy, with the price and the saving that the report states",
    ),
    Topic(
        "Heating",
        "Opvarmning",
        "how the home is heated now, and the use of energy that the report calculates",
    ),
)
_ASK_RULES = (
    "Find each rule about one of the topics below that can matter to the owner of this one home. Leave out "
    "the aims of the plan, how it came about, and rules for other parts of the area."
)
_ASK_TOPICS = "Find each passage about one of the topics below that a buyer of this one home must know."

_ASK_REMARKS = (
    "Find each remark of the inspector about damage or a fault. Give the part of the home that it is about "
    "in `about`. Leave out what the seller says, the parts without a remark, and the general explanations."
)

DOCUMENT_TYPES = {
    one.kind: one
    for one in (
        DocumentType(
            DocumentKind.CONDITION,
            "Condition report",
            "tilstandsrapport",
            _ASK_REMARKS,
            "technical",
            _CONDITION,
        ),
        DocumentType(
            DocumentKind.ELECTRICAL,
            "Electrical report",
            "elinstallationsrapport",
            _ASK_REMARKS,
            "technical",
            _ELECTRICAL,
        ),
        DocumentType(DocumentKind.PLAN, "Local plan", "lokalplan", _ASK_RULES, "legal", topics=_PLAN),
        DocumentType(
            DocumentKind.ASSOCIATION,
            "Papers of the association or the sale",
            "regnskab, referat, vedtægter, prospekt",
            _ASK_TOPICS,
            "legal",
            topics=_ASSOCIATION,
        ),
        DocumentType(
            DocumentKind.ENERGY,
            "Energy label report",
            "energimærkningsrapport",
            _ASK_TOPICS,
            "technical",
            topics=_ENERGY,
        ),
    )
}
