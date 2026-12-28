"""The kinds of documents that the user can add to a home, and the grades in them.

The grades are those of the report itself. The two reports use the same colours for different things.
https://erhvervsstyrelsen.dk/vejledning-haandbog-for-autoriserede-elinstallatoervirksomheder-der-udarbejder-elinstallationsrapporter
"""

from __future__ import annotations

from typing import NamedTuple

from boligradar.model import DocumentKind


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


class DocumentType(NamedTuple):
    kind: DocumentKind
    label: str
    ask: str  # what the model looks for
    grades: tuple[Grade, ...] = ()  # in the order in which a buyer must look at them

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

_ASK_REMARKS = (
    "Find each remark of the inspector about damage or a fault. Give the part of the home that it is about "
    "in `about`, in Danish, such as 'Tag' or 'Kælder, ydervæg'. Leave out what the seller says, the parts "
    "without a remark, and the general explanations."
)

DOCUMENT_TYPES = {
    one.kind: one
    for one in (
        DocumentType(DocumentKind.CONDITION, "Condition report", _ASK_REMARKS, _CONDITION),
        DocumentType(DocumentKind.ELECTRICAL, "Electrical report", _ASK_REMARKS, _ELECTRICAL),
    )
}
