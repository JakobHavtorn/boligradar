"""Says why a value of a home is unknown. It claims no more than we know."""

from __future__ import annotations

from collections.abc import Mapping

from boligradar.model import HomeType, Surroundings
from boligradar.search.fields import FIELDS, Field, Subject, is_known
from boligradar.search.market import Basis, Gap

# Why a register that answered has no value, for those where "not in the register" would say something else.
_NOT_THERE = {
    "noise": "not mapped here",
    "nature": "its plot is not in the register",
    "open_water": "its plot is not in the register",
}


def reasons_of(subject: Subject, fields: Mapping[str, Field]) -> dict[str, str]:
    """A reason for each unknown value of these fields that the home can have, by the key of the field."""
    unknown = {
        key: _why(field, subject)
        for key, field in fields.items()
        if field.applies_to(subject) and not is_known(field.read(subject))
    }
    return unknown | dict(subject.reasons)


def is_unreadable(field: Field, subject: Subject) -> bool:
    """Whether the value stands in a part of the page of the listing that looks changed."""
    return not subject.home.unreadable.isdisjoint(field.facts)


def _why(field: Field, subject: Subject) -> str:
    if field.key == "own_rating":
        return "not rated"
    if reason := subject.reasons.get(field.key):
        return reason
    if field.compared_with and (reason := _why_not_compared(field.compared_with, subject)):
        return reason
    missing = [other for key in field.needs if _is_missing(other := FIELDS[key], subject)]
    if missing:
        return f"needs {_missing(missing, subject)}"
    return "we cannot estimate it" if field.is_estimate else _what_we_did(field, subject)


def _is_missing(field: Field, subject: Subject) -> bool:
    return field.applies_to(subject) and not is_known(field.read(subject))


def _missing(fields: list[Field], subject: Subject) -> str:
    """Such as "price and rooms, not found; heating, not checked yet"."""
    names: dict[str, list[str]] = {}
    for field in fields:
        state = subject.reasons.get(field.key) or _what_we_did(field, subject)
        names.setdefault(state, []).append(field.label[:1].lower() + field.label[1:])
    return "; ".join(f"{' and '.join(labels)}, {state}" for state, labels in names.items())


def _what_we_did(field: Field, subject: Subject) -> str:
    """What we did to find a fact. A fact table can leave out what the text or a photo shows."""
    if field.register:
        if not is_checked(field.register, subject.home.surroundings):
            return "not checked yet"
        return _NOT_THERE.get(field.register, "not in the register")
    if not subject.home.is_read:
        return "not read yet"
    return "could not be read" if is_unreadable(field, subject) else "not found"


def is_checked(part: str, surroundings: Surroundings) -> bool:
    return bool(getattr(surroundings, part))


def _why_not_compared(basis: Basis, subject: Subject) -> str | None:
    """None when a value of the home itself is missing."""
    home, found = subject.home, subject.market.compare(subject.home, basis)
    if found.gap is Gap.NO_PLACE:
        return "we do not know where the home is"
    if found.gap is not Gap.TOO_FEW:
        return None
    postcode = home.address.postcode
    kind = "apartments" if home.home_type is HomeType.APARTMENT else "homes"
    others = "similar homes nearby" if basis is Basis.SIMILAR else f"{kind} in {postcode}"
    return f"too few {others} to compare ({len(found.others)})"
