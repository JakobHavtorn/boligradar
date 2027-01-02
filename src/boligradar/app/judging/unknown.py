"""Says why a value of a home is unknown. It claims no more than we know."""

from __future__ import annotations

from collections.abc import Mapping

from boligradar.model import HomeType, Sentence, Surroundings, TextKey, sentence
from boligradar.search.fields import FIELDS, Field, Subject, is_known
from boligradar.search.market import Basis, Gap

# Why a register that answered has no value, for those where "not in the register" would say something else.
_NOT_THERE = {
    "noise": TextKey.REASON_NOT_MAPPED_HERE,
    "nature": TextKey.REASON_PLOT_NOT_IN_REGISTER,
    "open_water": TextKey.REASON_PLOT_NOT_IN_REGISTER,
}


def reasons_of(subject: Subject, fields: Mapping[str, Field]) -> dict[str, Sentence]:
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


def _why(field: Field, subject: Subject) -> Sentence:
    if field.key == "own_rating":
        return sentence(TextKey.REASON_NOT_RATED)
    if reason := subject.reasons.get(field.key):
        return reason
    if field.compared_with and (reason := _why_not_compared(field.compared_with, subject)):
        return reason
    missing = [other for key in field.needs if _is_missing(other := FIELDS[key], subject)]
    if missing:
        return sentence(TextKey.REASON_NEEDS, *(one.key for one in missing))
    if field.is_estimate:
        return sentence(TextKey.REASON_CANNOT_ESTIMATE)
    return _what_we_did(field, subject)


def _is_missing(field: Field, subject: Subject) -> bool:
    return field.applies_to(subject) and not is_known(field.read(subject))


def _what_we_did(field: Field, subject: Subject) -> Sentence:
    """What we did to find a fact. A fact table can leave out what the text or a photo shows."""
    if field.register:
        if not is_checked(field.register, subject.home.surroundings):
            return sentence(TextKey.REASON_NOT_CHECKED_YET)
        return sentence(_NOT_THERE.get(field.register, TextKey.REASON_NOT_IN_REGISTER))
    if not subject.home.is_read:
        return sentence(TextKey.REASON_NOT_READ_YET)
    if is_unreadable(field, subject):
        return sentence(TextKey.REASON_COULD_NOT_BE_READ)
    return sentence(TextKey.REASON_NOT_FOUND)


def is_checked(part: str, surroundings: Surroundings) -> bool:
    return bool(getattr(surroundings, part))


def _why_not_compared(basis: Basis, subject: Subject) -> Sentence | None:
    """None when a value of the home itself is missing."""
    home, found = subject.home, subject.market.compare(subject.home, basis)
    if found.gap is Gap.NO_PLACE:
        return sentence(TextKey.REASON_NO_POSITION)
    if found.gap is not Gap.TOO_FEW:
        return None
    postcode = home.address.postcode
    if basis is Basis.SIMILAR:
        return sentence(TextKey.REASON_TOO_FEW_SIMILAR, str(len(found.others)))
    kind = (
        TextKey.REASON_TOO_FEW_APARTMENTS
        if home.home_type is HomeType.APARTMENT
        else TextKey.REASON_TOO_FEW_HOMES
    )
    return sentence(kind, postcode, str(len(found.others)))
