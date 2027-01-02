"""What the page shows of the reading of a home: each fact with the evidence that it rests on."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import datetime
from difflib import SequenceMatcher
from itertools import pairwise
from typing import Literal

from pydantic import BaseModel

from boligradar.app.reading.reading_desk import Inputs, Progress, ReadingState, inputs_of
from boligradar.app.storage.home_reading_store import StoredReading
from boligradar.extraction.reading import texts_of
from boligradar.facts import FactType, home_facts
from boligradar.model import (
    CitedFinding,
    Confidence,
    Conflict,
    Evidence,
    FactValue,
    FoundFact,
    Home,
    HomeReading,
    Photo,
    ReadParking,
    Sentence,
    TextKey,
    in_english,
    sentence,
)


class EvidenceView(BaseModel):
    """One thing that a fact rests on, as the page shows it."""

    source: str | None = None  # the source of the text, when a quote proves the fact
    quote: str | None = None
    photo: str | None = None  # the path of the file. None when we no longer have it.
    caption: str | None = None
    finding: Sentence | None = None  # such as "Also in the condition report, page 12"


class FactView(BaseModel):
    key: str
    label: Sentence
    value: FactValue
    confidence: Confidence
    evidence: list[EvidenceView] = []


class ConflictSideView(BaseModel):
    value: FactValue
    evidence: list[EvidenceView] = []


class ConflictView(BaseModel):
    """A fact whose sources disagree, with each answer and its evidence."""

    key: str
    label: Sentence
    sides: list[ConflictSideView]


class CorrectionView(BaseModel):
    key: str
    label: Sentence
    value: FactValue | None  # None when the user only rejects what the model read


_PARKING_LABELS = {
    "kind": TextKey.PARKING_NAMED,
    "cars": TextKey.PARKING_CARS,
    "placement": TextKey.PARKING_PLACE,
    "ev_charger": TextKey.PARKING_CHARGER,
}


def parking_facts(one: ReadParking, reading: HomeReading | None = None) -> list[FactView]:
    """What the reading says about one garage or carport. The first fact proves that it is there."""
    return [
        _fact(part, sentence(_PARKING_LABELS[part]), found, reading, {}, {})
        for part in ("kind", "cars", "placement", "ev_charger")
        if (found := getattr(one, part)) is not None
    ]


class ChangeOfText(BaseModel):
    """What an agent changed in one text, by sentence."""

    since: datetime  # when we read the text before the change
    removed: list[str]
    added: list[str]


class ReadTextView(BaseModel):
    """One text of the home, as it is now."""

    id: str  # such as "text:danbolig"
    source: str
    text: str
    changes: list[ChangeOfText]  # what the agent changed, with the newest first


type News = Literal["texts", "photos", "findings", "questions"]


class ReadingView(BaseModel):
    state: ReadingState
    problem: Sentence | None
    read: datetime | None  # when the model last read the home
    model: str | None
    is_old: bool  # whether an input changed since the reading
    news: list[News]  # what changed: the texts, the photos, the findings, the questions
    photos_shown: int  # how many photos the model got
    photos_offered: int  # how many photos the home has
    photos_missed: int  # how many we could not get
    facts: list[FactView]  # each with the evidence that it rests on
    not_stated: list[Sentence]  # the labels of what no source states
    unverified: list[Sentence]  # the labels of what the model claimed without evidence that holds
    conflicts: list[ConflictView]
    questions: list[str]  # that the model suggests for the agent
    corrections: list[CorrectionView]  # what the user says about the facts
    texts: list[ReadTextView]

    @classmethod
    def of(
        cls,
        home: Home,
        readings: Sequence[StoredReading],
        progress: Progress,
        catalogue: Mapping[str, FactType],
        photos: Sequence[Photo],  # the photos of the listing whose photos count
        path_of: Mapping[str, str],  # the address of a photo -> where the page finds it
        captions: Mapping[str, str | None],  # the address of a photo -> what the agent calls it
    ) -> ReadingView:
        facts = home_facts(home.home_type, catalogue)
        stored = readings[-1] if readings else None
        reading = stored.reading if stored else None
        asked = set(reading.found.own_questions) if reading else set()
        known = {key: fact for key, fact in facts.items() if not fact.is_own or key in asked}
        stated: Mapping[str, FoundFact] = reading.found.facts if reading else {}
        unverified = set(reading.found.unverified) & set(known) if reading else set()
        listings = texts_of(home)
        sources = {id_: listing.source for listing, id_, _ in listings}
        current = inputs_of(home, facts, photos)
        news = _news(current, reading)
        return cls(
            state=progress.state,
            problem=progress.problem,
            read=reading and reading.at,
            model=reading and reading.model,
            is_old=bool(news),
            news=news,
            photos_shown=len(reading.photos) if reading else 0,
            photos_offered=len(photos),
            photos_missed=len(reading.missed) if reading else 0,
            facts=[
                _fact(key, known[key].label, one, reading, path_of, captions)
                for key, one in stated.items()
                if key in known
            ],
            not_stated=[known[key].label for key in known if key not in stated and key not in unverified]
            if reading
            else [],
            unverified=[known[key].label for key in known if key in unverified],
            conflicts=[
                _conflict(one, known[one.key], reading, path_of, captions)
                for one in (reading.found.conflicts if reading else ())
                if one.key in known
            ],
            questions=list(reading.found.questions) if reading else [],
            corrections=[
                CorrectionView(key=key, label=catalogue[key].label, value=one.value)
                for key, one in home.corrections.items()
                if key in catalogue
            ],
            texts=[
                ReadTextView(
                    id=id_,
                    source=sources[id_],
                    text=text,
                    changes=_changes(id_, text, readings),
                )
                for _, id_, text in listings
            ],
        )


def _fact(
    key: str,
    label: Sentence,
    one: FoundFact,
    reading: HomeReading | None,
    path_of: Mapping[str, str],
    captions: Mapping[str, str | None],
) -> FactView:
    return FactView(
        key=key,
        label=label,
        value=one.value,
        confidence=one.confidence,
        evidence=[
            _evidence(piece, reading, path_of, captions) for piece in one.evidence if piece is not None
        ],
    )


def _evidence(
    piece: Evidence,
    reading: HomeReading | None,
    path_of: Mapping[str, str],
    captions: Mapping[str, str | None],
) -> EvidenceView:
    if piece.text is not None:
        return EvidenceView(
            source=reading.sources.get(piece.text) if reading else None,
            quote=piece.quote,
        )
    if piece.photo is not None and reading is not None and 1 <= piece.photo <= len(reading.photos):
        url = reading.photos[piece.photo - 1]
        return EvidenceView(photo=path_of.get(url), caption=captions.get(url))
    if piece.finding is not None and reading is not None:
        cited = next((one for one in reading.findings if one.id == piece.finding), None)
        return EvidenceView(finding=_of_finding(cited) if cited else None)
    return EvidenceView()


def _of_finding(cited: CitedFinding) -> Sentence:
    label = in_english(cited_label(cited))
    return sentence(TextKey.EVIDENCE_IN_REPORT, label, str(cited.page))


def cited_label(cited: CitedFinding) -> Sentence:
    """The name of the report that a finding cites, in the chosen language."""
    from boligradar.documents import DOCUMENT_TYPES

    return DOCUMENT_TYPES[cited.kind].label


def _conflict(
    one: Conflict,
    fact: FactType,
    reading: HomeReading | None,
    path_of: Mapping[str, str],
    captions: Mapping[str, str | None],
) -> ConflictView:
    return ConflictView(
        key=one.key,
        label=fact.label,
        sides=[
            ConflictSideView(
                value=side.value,
                evidence=[
                    _evidence(piece, reading, path_of, captions)
                    for piece in side.evidence
                    if piece is not None
                ],
            )
            for side in one.sides
        ],
    )


def _news(inputs: Inputs, reading: HomeReading | None) -> list[News]:
    """What changed since the reading. Empty when the reading is current."""
    if reading is None or inputs.fingerprint == reading.fingerprint:
        return []
    news: list[News] = []
    if inputs.texts != reading.texts:
        news.append("texts")
    if inputs.photos != reading.photos:
        news.append("photos")
    if [one.id for one in inputs.findings] != [one.id for one in reading.findings]:
        news.append("findings")
    return news or ["questions"]


def _changes(id_: str, now: str, readings: Sequence[StoredReading]) -> list[ChangeOfText]:
    """What changed in one text, by sentence, with the newest change first."""
    versions = [(one.reading.at, one.reading.texts.get(id_, "")) for one in readings]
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
