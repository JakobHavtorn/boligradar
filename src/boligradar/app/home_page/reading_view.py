"""What the page shows of the readings of a home."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence, Set
from datetime import datetime
from difflib import SequenceMatcher
from itertools import pairwise

from pydantic import BaseModel

from boligradar.app.home_page.photo_view import PhotosView
from boligradar.app.reading.reading_desk import Progress, ReadingState, texts_of, to_read
from boligradar.app.storage.reading_store import Reading
from boligradar.facts import FactType, text_facts
from boligradar.model import Confidence, FactValue, Home, Quoted, ReadParking, Sentence, TextKey, sentence


class FactView(BaseModel):
    key: str
    label: Sentence
    value: FactValue
    quote: str
    confidence: Confidence

    @classmethod
    def of(cls, key: str, label: Sentence, fact: Quoted) -> FactView:
        return cls(key=key, label=label, value=fact.value, quote=fact.quote, confidence=fact.confidence)


def parking_facts(one: ReadParking) -> list[FactView]:
    """What the text says about one garage or carport. The first fact proves that it is there."""
    parts = [
        ("cars", sentence(TextKey.PARKING_CARS), one.cars),
        ("placement", sentence(TextKey.PARKING_PLACE), one.placement),
    ]
    parts.append(("ev_charger", sentence(TextKey.PARKING_CHARGER), one.ev_charger))
    return [
        FactView.of("kind", sentence(TextKey.PARKING_NAMED), one.kind),
        *(FactView.of(key, label, fact) for key, label, fact in parts if fact),
    ]


class CorrectionView(BaseModel):
    key: str
    label: Sentence
    value: FactValue | None  # None when the user only rejects what the model read


class ChangeOfText(BaseModel):
    """What an agent changed in a text, by sentence."""

    since: datetime  # when we read the text before the change
    removed: list[str]
    added: list[str]


class ReadTextView(BaseModel):
    """One text of the home, with what the model read in it."""

    listing_id: int
    source: str
    text: str  # as it is now
    read: datetime | None  # None when nobody has read it
    model: str | None
    is_old: bool  # whether the text has changed since
    facts: list[FactView]
    not_stated: list[Sentence]  # the labels of what the text does not say
    unverified: list[Sentence]  # the labels of what the model claimed without a proof
    changes: list[ChangeOfText]  # what the agent changed in the text, by sentence, with the newest first


class ReadingView(BaseModel):
    state: ReadingState
    problem: Sentence | None
    has_new_text: bool  # whether the model has not read a text as it is now
    photos: PhotosView
    texts: list[ReadTextView]
    # What the user says about the facts. The value None only rejects what the model read.
    corrections: list[CorrectionView]
    questions: list[str]  # that the model suggests for the agent

    @classmethod
    def of(
        cls,
        home: Home,
        readings: Mapping[int, Sequence[Reading]],
        progress: Progress,
        catalogue: Mapping[str, FactType],
        photos: PhotosView,
    ) -> ReadingView:
        def labels(keys: Set[str]) -> list[Sentence]:
            return [fact.label for key, fact in catalogue.items() if key in keys]

        facts_of_text = text_facts(home.home_type, catalogue)
        texts, questions = [], dict[str, None]()
        for listing, text in texts_of(home):
            own = readings.get(listing.id, ())
            last = own[-1] if own else None
            facts = last.found.facts if last else {}
            asked = set(last.found.own_questions) if last else set()
            known = {key: fact for key, fact in facts_of_text.items() if not fact.is_own or key in asked}
            unverified = set(last.found.unverified) & set(known) if last else set()
            texts.append(
                ReadTextView(
                    listing_id=listing.id,
                    source=listing.source,
                    text=text,
                    read=last and last.at,
                    model=last and last.model,
                    is_old=last is not None and last.text != text,
                    facts=[
                        FactView.of(key, known[key].label, fact)
                        for key, fact in facts.items()
                        if key in known
                    ],
                    not_stated=labels(set(known) - set(facts) - unverified) if last else [],
                    unverified=labels(unverified),
                    changes=_changes(own, text),
                )
            )
            questions |= dict.fromkeys(last.found.questions if last else ())
        return cls(
            state=progress.state,
            problem=progress.problem,
            has_new_text=bool(to_read(home, readings, facts_of_text)),
            photos=photos,
            texts=texts,
            corrections=[
                CorrectionView(key=key, label=catalogue[key].label, value=one.value)
                for key, one in home.corrections.items()
                if key in catalogue
            ],
            questions=list(questions),
        )


def _changes(readings: Sequence[Reading], now: str) -> list[ChangeOfText]:
    """The newest change first."""
    versions = [(one.at, one.text) for one in readings]
    if not versions:
        return []
    changes = []
    for (since, before), (_, after) in pairwise([*versions, (versions[-1][0], now)]):
        old, new = _sentences(before), _sentences(after)
        removed: list[str] = []
        added: list[str] = []
        for kind, one, two, three, four in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
            if kind != "equal":
                removed += old[one:two]
                added += new[three:four]
        if removed or added:
            changes.append(ChangeOfText(since=since, removed=removed, added=added))
    return changes[::-1]


def _sentences(text: str) -> list[str]:
    return [" ".join(one.split()) for one in re.split(r"(?<=[.!?])\s+|\n+", text) if one.strip()]
