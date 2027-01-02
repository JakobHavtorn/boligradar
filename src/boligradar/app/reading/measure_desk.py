"""Lets a person label homes, and measures how often a model says the same."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from decimal import Decimal
from typing import NamedTuple

from boligradar.app.reading.model_desk import ModelDesk, Purpose
from boligradar.app.reading.photo_desk import PhotoDesk
from boligradar.app.reading.reading_desk import (
    PHOTO_VERSIONS,
    TEXT_VERSIONS,
    known_fields,
    known_for_photos,
    texts_of,
)
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.label_store import Label, LabelStore, Material, Medium, Trial
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.photo_files import MEDIA_TYPE, PhotosUnavailable
from boligradar.extraction.accuracy import Accuracy
from boligradar.extraction.harness import Fault, HarnessError, Picture, Question, Reply
from boligradar.extraction.photos import ShownPhoto, look_at_photos
from boligradar.extraction.reading import read_text
from boligradar.facts import FactType, photo_facts, text_facts
from boligradar.model import FactValue, Home, HomeType, TextKey, sentence

_VERSIONS = {Medium.TEXT: TEXT_VERSIONS, Medium.PHOTOS: PHOTO_VERSIONS}
_PURPOSES = {Medium.TEXT: Purpose.READING, Medium.PHOTOS: Purpose.PHOTOS}


class Measured(NamedTuple):
    """How one model did on the texts or the photos that a person has labelled."""

    trials: int
    unanswered: int  # those of them without an answer that we can use. Each stated fact in them is missed.
    waiting: int  # labels that this model must still be tried on
    facts: dict[str, Accuracy]
    after_retry: Accuracy  # of the facts whose first quote we rejected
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
    """What a model said about one text or one set of photos."""

    facts: dict[str, FactValue]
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
        model: ModelDesk,
        clock: Callable[[], datetime] = now,
    ) -> None:
        self.labels = labels
        self._homes = homes
        self._questions = questions
        self._photos = photos
        self._model = model
        self._clock = clock

    def materials(self, home: Home) -> list[Material]:
        """What a person can label: the first text of the home, and the photos that a model got to see."""
        found = [Material(listing.id, Medium.TEXT, text) for listing, text in texts_of(home)[:1]]
        looks = self._photos.store.last_looks(one.id for one in home.listings)
        photos = self._photos.store.of_listings(looks)
        for listing in home.ranked:
            if (look := looks.get(listing.id)) is None:
                continue
            shown = tuple(one for one in photos.get(listing.id, []) if one.url in look.shown)
            if shown:
                found.append(Material.of_photos(listing.id, shown))
                break
        return found

    def facts(self, home_type: HomeType, medium: Medium) -> dict[str, FactType]:
        """What the person and the model must say about a text or about photos."""
        facts = self._questions.facts()
        if medium is Medium.TEXT:
            return text_facts(home_type, facts)
        return {key: facts[key] for key in photo_facts(home_type, facts)}

    def next_home(self, besides: int) -> int | None:
        """Another home that a model has read and nobody has labelled."""
        labelled = {one.material for one in self.labels.all()}
        for home in self._homes.all():
            is_read = any(one.reading or one.photo_reading for one in home.listings)
            if home.id != besides and is_read and not labelled.issuperset(self.materials(home)):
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
        home, material = self._homes.get(label.home_id), label.material
        if home is None:
            return
        facts = self.facts(home.home_type, material.medium)
        replies: list[Reply] = []

        def ask(question: Question) -> Reply:
            purpose, versions = _PURPOSES[material.medium], _VERSIONS[material.medium]
            replies.append(self._model.ask(purpose, question, versions, model=model))
            return replies[-1]

        try:
            found = self._answers(home, material, facts, ask)
        except HarnessError as error:
            if error.fault is not Fault.BAD_REPLY:
                raise
            found = _Found({}, is_answered=False)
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
        )
        self.labels.add_trial(material, model, _VERSIONS[material.medium], trial, self._clock())

    def _answers(
        self,
        home: Home,
        material: Material,
        facts: Mapping[str, FactType],
        ask: Callable[[Question], Reply],
    ) -> _Found:
        if material.medium is Medium.TEXT:
            read = read_text(material.content, known_fields(home), facts, ask)
            return _Found(
                {key: one.value for key, one in read.facts.items()},
                after_retry=tuple(key for key, one in read.facts.items() if one.tries > 1),
                claims=len(read.attempts),
                rejected=sum(one.rejected is not None for one in read.attempts),
            )
        stored = self._photos.files.get(material.photos, lambda: None).photos
        if len(stored) < len(material.photos):
            raise PhotosUnavailable(sentence(TextKey.ERROR_PHOTOS_GONE))
        shown = [ShownPhoto(photo, Picture(data, MEDIA_TYPE)) for photo, data in stored]
        seen = look_at_photos(shown, known_for_photos(home, self._questions.facts()), facts, ask)
        return _Found({key: one.value for key, one in seen.items()})

    def measure(self, model: str) -> dict[Medium, Measured]:
        """Compares the labels with the trials so far."""
        trials = self.labels.trials(model, _VERSIONS)
        known, missing = self._questions.facts(), self.missing(model)
        pairs = [(one, trial) for one in self.labels.all() if (trial := trials.get(one.material)) is not None]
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
        possible = {
            Medium.TEXT: [key for key, one in facts.items() if one.in_text],
            Medium.PHOTOS: [key for key, one in facts.items() if one.in_photos],
        }
        return {
            medium: {key: found[medium].facts.get(key, Accuracy()) for key in keys}
            for medium, keys in possible.items()
        }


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
        after_retry=after_retry,
        claims=sum(trial.claims for _, trial in pairs),
        rejected=sum(trial.rejected for _, trial in pairs),
        seconds=sum(trial.seconds for _, trial in pairs),
        cost=None if None in costs else sum((one for one in costs if one), Decimal(0)),
    )
