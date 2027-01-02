"""Lets a person label a home, and measures how often a model says the same.

One part holds all that one reading of a home rests on: the texts, the photos and the findings of the
reports. The person weighs them together, exactly as the model must.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from decimal import Decimal
from typing import NamedTuple

from pydantic import TypeAdapter

from boligradar.app.reading.model_desk import ModelDesk, Purpose
from boligradar.app.reading.photo_desk import PhotoDesk
from boligradar.app.reading.reading_desk import (
    READER_VERSIONS,
    corrections_of,
    findings_of,
    known_fields,
)
from boligradar.app.storage.home_reading_store import HomeReadingStore
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.label_store import Label, LabelStore, Material, Medium, Trial
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.photo_files import MEDIA_TYPE, PhotosUnavailable
from boligradar.extraction.accuracy import Accuracy
from boligradar.extraction.harness import Fault, HarnessError, Picture, Question, Reply
from boligradar.extraction.photos import ShownPhoto, choose
from boligradar.extraction.reading import read_home, texts_of
from boligradar.facts import FactType, home_facts, photo_facts
from boligradar.model import (
    CitedFinding,
    FactValue,
    FoundFact,
    Home,
    HomeType,
    Photo,
    TextKey,
    sentence,
)

_VERSIONS = {Medium.HOME: READER_VERSIONS}
_PURPOSE = Purpose.READING
_MOST_EVIDENCE = 6

_TEXTS = TypeAdapter(dict[str, str])
_PHOTOS = TypeAdapter(tuple[Photo, ...])
_FINDINGS = TypeAdapter(tuple[CitedFinding, ...])

# How a fact's evidence names its kind: text quotes, photos, both, or a finding of a report.
TEXT_ONLY = "text"
PHOTOS_ONLY = "photos"
BOTH = "both"
WITH_FINDING = "finding"


class Measured(NamedTuple):
    """How one model did on the homes that a person has labelled."""

    trials: int
    unanswered: int  # those of them without an answer that we can use. Each stated fact in them is missed.
    waiting: int  # labels that this model must still be tried on
    facts: dict[str, Accuracy]
    evidence: dict[str, Accuracy]  # by the kind of evidence: text only, photos only, both, with a finding
    after_retry: Accuracy  # of the facts whose first evidence we rejected
    claims: int
    rejected: int
    seconds: float
    cost: Decimal | None  # None when a reply did not say what it cost

    @property
    def together(self) -> Accuracy:
        total = Accuracy()
        for one in self.facts.values():
            total = total.plus(one)
        return total


class _Found(NamedTuple):
    """What a model said about one home."""

    facts: dict[str, FactValue]
    evidence: dict[str, str]  # the kind of evidence behind each fact
    is_answered: bool = True
    after_retry: tuple[str, ...] = ()
    claims: int = 0
    rejected: int = 0


class MeasureDesk:
    def __init__(
        self,
        labels: LabelStore,
        homes: HomeStore,
        questions: OwnQuestionStore,
        photos: PhotoDesk,
        home_readings: HomeReadingStore,
        model: ModelDesk,
        clock: Callable[[], datetime] = now,
    ) -> None:
        self.labels = labels
        self._homes = homes
        self._questions = questions
        self._photos = photos
        self._home_readings = home_readings
        self._model = model
        self._clock = clock

    def materials(self, home: Home) -> list[Material]:
        """What a person can label: the inputs of the reading of the home, as one part.

        Before any reading, the inputs of the reading that is due: the texts, the photos that the model would
        get, and the findings of the documents.
        """
        facts = home_facts(home.home_type, self._questions.facts())
        findings = findings_of(home)
        listings = texts_of(home)
        stored = self._home_readings.last(home.id)
        if stored is None:
            _, offered = self._photos.of_home(home)
            chosen = choose(offered, photo_facts(home.home_type, facts), self._photos.limit)
            if not listings and not chosen:
                return []
            return [
                Material.of_home(
                    home.ranked[0].id,
                    {id_: text for _, id_, text in listings},
                    tuple(chosen),
                    findings,
                )
            ]
        reading = stored.reading
        known_photos = {
            one.url: one
            for some in self._photos.store.of_listings(one.id for one in home.listings).values()
            for one in some
        }
        return [
            Material.of_home(
                home.ranked[0].id,
                reading.texts,
                tuple(known_photos.get(url, Photo(url=url)) for url in reading.photos),
                reading.findings,
            )
        ]

    def facts(self, home_type: HomeType, medium: Medium) -> dict[str, FactType]:
        """What the person and the model must say about one home."""
        return home_facts(home_type, self._questions.facts())

    def next_home(self, besides: int) -> int | None:
        """Another home that a model has read and nobody has labelled."""
        labelled = {one.material for one in self.labels.all()}
        for home in self._homes.all():
            if (
                home.id != besides
                and home.reading is not None
                and not labelled.issuperset(self.materials(home))
            ):
                return home.id
        return None

    def missing(self, model: str) -> list[Label]:
        """The labels that this model must still be tried on."""
        trials = self.labels.trials(model, _VERSIONS)
        known = self._questions.facts().keys()
        return [
            one
            for one in self.labels.all()
            if (trial := trials.get(one.material)) is None
            or not (one.facts.keys() & known) <= set(trial.asked)
        ]

    def try_model(self, label: Label, model: str) -> None:
        """Ask the model about what this label is about. The answers go to no home.

        An answer that nobody can use is a result too, so it counts. Raises ModelOff, PhotosUnavailable, and
        HarnessError when there is no answer at all.
        """
        home = self._homes.get(label.home_id)
        if home is None:
            return
        facts = self.facts(home.home_type, label.material.medium)
        replies: list[Reply] = []

        def ask(question: Question) -> Reply:
            replies.append(self._model.ask(_PURPOSE, question, _VERSIONS[Medium.HOME], model=model))
            return replies[-1]

        try:
            found = self._answers(home, label.material, facts, ask)
        except HarnessError as error:
            if error.fault is not Fault.BAD_REPLY:
                raise
            found = _Found({}, {}, is_answered=False)
        costs = [one.cost for one in replies]
        trial = Trial(
            facts=found.facts,
            asked=tuple(facts),
            is_answered=found.is_answered,
            after_retry=found.after_retry,
            claims=found.claims,
            rejected=found.rejected,
            seconds=sum(one.seconds for one in replies),
            cost=sum((one for one in costs if one), Decimal(0)) if costs and None not in costs else None,
            evidence=found.evidence,
        )
        self.labels.add_trial(label.material, model, _VERSIONS[Medium.HOME], trial, self._clock())

    def _answers(
        self,
        home: Home,
        material: Material,
        facts: Mapping[str, FactType],
        ask: Callable[[Question], Reply],
    ) -> _Found:
        texts, photos, findings = material.home
        stored = self._photos.files.get(photos, lambda: None).photos
        if len(stored) < len(photos):
            raise PhotosUnavailable(sentence(TextKey.ERROR_PHOTOS_GONE))
        shown = [ShownPhoto(one, Picture(data, MEDIA_TYPE)) for one, data in stored]
        read = read_home(
            texts,
            shown,
            findings,
            known_fields(home),
            corrections_of(home),
            facts,
            ask,
        )
        return _Found(
            {key: one.value for key, one in read.facts.items()},
            {key: kind_of(one) for key, one in read.facts.items()},
            after_retry=tuple(key for key, one in read.facts.items() if one.tries > 1),
            claims=len(read.attempts),
            rejected=sum(bool(one.reasons) for one in read.attempts),
        )

    def measure(self, model: str) -> dict[Medium, Measured]:
        """Compares the labels with the trials so far."""
        trials = self.labels.trials(model, _VERSIONS)
        known, missing = self._questions.facts(), self.missing(model)
        pairs = [
            (one, trial)
            for one, trial in ((one, trials.get(one.material)) for one in self.labels.all())
            if trial is not None
        ]
        return {
            medium: _measured(
                known,
                [(one.facts, trial) for one, trial in pairs if one.material.medium is medium],
                waiting=sum(one.material.medium is medium for one in missing),
            )
            for medium in Medium
        }

    def of_reading(self) -> dict[Medium, dict[str, Accuracy]]:
        """How often the model that reads the homes now is right, for each fact that it can find."""
        found = self.measure(self._model.reading_model)
        facts = self._questions.facts()
        return {medium: {key: found[medium].facts.get(key, Accuracy()) for key in facts} for medium in Medium}


def kind_of(one: FoundFact) -> str:
    """The kind of evidence behind a fact: text quotes only, photos only, both, or a finding of a report."""
    has_text = any(piece.text is not None for piece in one.evidence)
    has_photo = any(piece.photo is not None for piece in one.evidence)
    if any(piece.finding is not None for piece in one.evidence):
        return WITH_FINDING
    if has_text and has_photo:
        return BOTH
    return TEXT_ONLY if has_text else PHOTOS_ONLY


def _measured(
    known: Mapping[str, FactType],
    pairs: list[tuple[Mapping[str, FactValue | None], Trial]],
    waiting: int,
) -> Measured:
    facts = {
        key: accuracy
        for key in known
        if any(
            accuracy := Accuracy.of(
                (label[key], trial.facts.get(key))
                for label, trial in pairs
                if key in label and key in trial.asked
            )
        )
    }
    evidence = {
        kind: Accuracy.of(
            (label[key], trial.facts.get(key))
            for label, trial in pairs
            for key, one in trial.evidence.items()
            if one == kind and key in label and key in trial.asked
        )
        for kind in (TEXT_ONLY, PHOTOS_ONLY, BOTH, WITH_FINDING)
    }
    after_retry = Accuracy.of(
        (label[key], trial.facts.get(key))
        for label, trial in pairs
        for key in trial.after_retry
        if key in label and key in known
    )
    costs = [trial.cost for _, trial in pairs]
    return Measured(
        trials=len(pairs),
        unanswered=sum(not trial.is_answered for _, trial in pairs),
        waiting=waiting,
        facts=facts,
        evidence=evidence,
        after_retry=after_retry,
        claims=sum(trial.claims for _, trial in pairs),
        rejected=sum(trial.rejected for _, trial in pairs),
        seconds=sum(trial.seconds for _, trial in pairs),
        cost=None if None in costs else sum((one for one in costs if one), Decimal(0)),
    )
