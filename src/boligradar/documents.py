"""The kinds of documents that the user can add to a home, and what a model looks for in them.

The grades are those of the report itself. The two reports use the same colours for different things.
https://erhvervsstyrelsen.dk/vejledning-haandbog-for-autoriserede-elinstallatoervirksomheder-der-udarbejder-elinstallationsrapporter
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import NamedTuple

from boligradar.model import (
    CitedFinding,
    DocumentKind,
    ElectricalState,
    HomeDocument,
    Language,
    ReportPart,
    Sentence,
    TextKey,
    sentence,
)

_NO_ELECTRICAL_REPORT = sentence(TextKey.REASON_NO_ELECTRICAL_REPORT)
_PAGE_NOT_READ = sentence(TextKey.REASON_PAGE_NOT_READ)
# The grades that the electrical report can give a finding, and what each means for the state.
_MOST_SERIOUS = "Risk of fire or shock"
_HAS_REMARKS = "Remarks"
_NO_REMARKS = "No remarks"
_WITH_REMARKS = frozenset({"Examine", "Unlawful", "K2", "K1"})


def electrical_state_of(documents: Iterable[HomeDocument]) -> ElectricalState:
    """What the graded findings of the current electrical report say about the installations.

    The state is unknown without a report that a model has read, and when a page of it is not read: unknown
    is not "no". A report about the common property of an apartment does not state the state of the home.
    """
    reports = [
        one for one in documents if one.kind is DocumentKind.ELECTRICAL and one.part is not ReportPart.COMMON
    ]
    report = max(reports, key=lambda one: one.newest_first, default=None)
    if report is None or report.reading is None:
        return ElectricalState(state=None, why=_NO_ELECTRICAL_REPORT)
    reading = report.reading
    findings = tuple(
        CitedFinding(
            id=f"finding:{number}",
            kind=report.kind,
            page=one.page,
            about=one.about,
            quote=one.quote,
            grade=one.grade,
            at=report.period_start or report.added.date(),
        )
        for number, one in enumerate(reading.findings, start=1)
    )
    if reading.unread:
        return ElectricalState(state=None, why=_PAGE_NOT_READ, findings=findings, at=reading.at)
    type_ = DOCUMENT_TYPES[DocumentKind.ELECTRICAL]
    grades = [type_.grade(one.grade) for one in reading.findings if one.grade]
    state = (
        _MOST_SERIOUS
        if any(one and one.is_most_serious for one in grades)
        else _HAS_REMARKS
        if any(one and one.value in _WITH_REMARKS for one in grades)
        else _NO_REMARKS
    )
    return ElectricalState(state=state, findings=findings, at=reading.at)


class Grade(NamedTuple):
    value: str  # what the model answers, and what we store
    label: Sentence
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
    label: Sentence
    danish: str  # the name that stands on the paper
    ask: str  # what the model looks for
    advice: Sentence  # the kind of advice that this is not
    grades: tuple[Grade, ...] = ()  # in the order in which a buyer must look at them
    topics: tuple[Topic, ...] = ()  # Without topics, a finding is about any part of the home.
    # The sentence that names this document in a red flag about serious remarks.
    remarks_key: TextKey = TextKey.RAW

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
    Grade(
        "Red", sentence(TextKey.GRADE_CONDITION_RED), "kritisk skade", _colour("rød[te]?") + "|kritisk", True
    ),
    Grade(
        "Yellow",
        sentence(TextKey.GRADE_CONDITION_YELLOW),
        "alvorlig skade",
        _colour("gule?") + "|(?<!mindre )alvorlig",
    ),
    Grade(
        "Black", sentence(TextKey.GRADE_CONDITION_BLACK), "mulig skade", _colour("sorte?") + "|mulige? skade"
    ),
    Grade(
        "Grey",
        sentence(TextKey.GRADE_CONDITION_GREY),
        "mindre alvorlig skade",
        _colour("gråt?") + "|mindre alvorlig",
    ),
    Grade("K3", sentence(TextKey.GRADE_CONDITION_K3), "old scale: kritisk skade", _code("3"), True),
    Grade("K2", sentence(TextKey.GRADE_CONDITION_K2), "old scale: alvorlig skade", _code("2")),
    Grade("UN", sentence(TextKey.GRADE_CONDITION_UN), "old scale: bør undersøges nærmere", _LOOK_INTO),
    Grade("K1", sentence(TextKey.GRADE_CONDITION_K1), "old scale: mindre alvorlig skade", _code("1")),
    Grade("K0", sentence(TextKey.GRADE_CONDITION_K0), "old scale: kosmetisk skade", _code("[0o]")),
)
_ELECTRICAL = (
    Grade(
        "Fire",
        sentence(TextKey.GRADE_ELECTRICAL_FIRE),
        "red: risiko for brand",
        _word("brand(?:fare|risiko)?") + "|" + _colour("rød[te]?"),
        True,
    ),
    Grade(
        "Shock",
        sentence(TextKey.GRADE_ELECTRICAL_SHOCK),
        "yellow: risiko for stød",
        _word("stød(?:fare|risiko)?") + "|" + _colour("gule?"),
        True,
    ),
    Grade(
        "Examine",
        sentence(TextKey.GRADE_ELECTRICAL_EXAMINE),
        "black with a question mark: undersøges nærmere",
        _LOOK_INTO,
    ),
    Grade(
        "Unlawful",
        sentence(TextKey.GRADE_ELECTRICAL_UNLAWFUL),
        "black with a stroke: ulovlig installation, without one of the risks",
        "ulovlig(?!.*(?:risiko|stød|brand))",
    ),
    Grade("K3", sentence(TextKey.GRADE_ELECTRICAL_K3), "old scale: K3", _code("3"), True),
    Grade("K2", sentence(TextKey.GRADE_ELECTRICAL_K2), "old scale: K2", _code("2")),
    Grade("K1", sentence(TextKey.GRADE_ELECTRICAL_K1), "old scale: K1", _code("1")),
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
            sentence(TextKey.DOC_CONDITION),
            "tilstandsrapport",
            _ASK_REMARKS,
            sentence(TextKey.DOC_ADVICE_TECHNICAL),
            _CONDITION,
            remarks_key=TextKey.FLAG_REMARKS_CONDITION,
        ),
        DocumentType(
            DocumentKind.ELECTRICAL,
            sentence(TextKey.DOC_ELECTRICAL),
            "elinstallationsrapport",
            _ASK_REMARKS,
            sentence(TextKey.DOC_ADVICE_TECHNICAL),
            _ELECTRICAL,
            remarks_key=TextKey.FLAG_REMARKS_ELECTRICAL,
        ),
        DocumentType(
            DocumentKind.PLAN,
            sentence(TextKey.DOC_PLAN),
            "lokalplan",
            _ASK_RULES,
            sentence(TextKey.DOC_ADVICE_LEGAL),
            topics=_PLAN,
        ),
        DocumentType(
            DocumentKind.ASSOCIATION,
            sentence(TextKey.DOC_ASSOCIATION),
            "regnskab, referat, vedtægter, prospekt",
            _ASK_TOPICS,
            sentence(TextKey.DOC_ADVICE_LEGAL),
            topics=_ASSOCIATION,
        ),
        DocumentType(
            DocumentKind.ENERGY,
            sentence(TextKey.DOC_ENERGY),
            "energimærkningsrapport",
            _ASK_TOPICS,
            sentence(TextKey.DOC_ADVICE_TECHNICAL),
            topics=_ENERGY,
        ),
    )
}
