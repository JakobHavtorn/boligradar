"""Prints how often a model is right. Two models get the same homes, so their counts can be compared."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence

from boligradar.app.reading.measure_desk import (
    BOTH,
    PHOTOS_ONLY,
    TEXT_ONLY,
    WITH_FINDING,
    Measured,
    MeasureDesk,
)
from boligradar.app.reading.model_desk import ModelOff
from boligradar.app.storage.label_store import Medium
from boligradar.app.storage.photo_files import PhotosUnavailable
from boligradar.extraction.harness import HarnessError
from boligradar.facts import FactType
from boligradar.model import TextKey, in_english

_TITLES = {Medium.HOME: ("home", "homes", TextKey.ACCURACY_HOME)}
_KINDS = {
    TEXT_ONLY: "facts that rest on a text only",
    PHOTOS_ONLY: "facts that rest on photos only",
    BOTH: "facts that rest on both",
    WITH_FINDING: "facts that also cite a finding",
}


def measure_models(desk: MeasureDesk, models: Sequence[str], facts: Mapping[str, FactType]) -> int:
    """Returns 1 when there is nothing to measure, or when a model gave no answer to something."""
    if not desk.labels.all():
        print("Nobody has labelled a home. Open a home, and press “Label this home”.", file=sys.stderr)
        return 1
    failed = False
    for model in models:
        missing = desk.missing(model)
        for number, label in enumerate(missing, start=1):
            print(f"Asking {model}: {number} of {len(missing)}", file=sys.stderr)
            try:
                desk.try_model(label, model)
            except ModelOff as error:
                print(error, file=sys.stderr)
                return 1
            except (HarnessError, PhotosUnavailable) as error:
                failed = True
                print(error, file=sys.stderr)
        for medium, measured in desk.measure(model).items():
            if measured.trials or measured.waiting:
                _show(model, medium, measured, facts)
    return int(failed)


def _show(model: str, medium: Medium, measured: Measured, facts: Mapping[str, FactType]) -> None:
    one, more, states = _TITLES[medium]
    count = measured.trials
    if measured.waiting:
        labels = count + measured.waiting
        print(f"\n{model} was not tried on {measured.waiting} of {labels} {more}. These counts can mislead.")
    if not count:
        return
    cost = "the cost is unknown" if measured.cost is None else f"${measured.cost / count:.4f} each"
    print(f"\n{model}, {count} {one if count == 1 else more}, {measured.seconds / count:.1f} s each, {cost}")
    if measured.unanswered:
        print(f"  No usable answer for {measured.unanswered} of {count}. Each stated fact in them is missed.")
    width = max((len(in_english(facts[key].label)) for key in measured.facts), default=0)
    for key, accuracy in measured.facts.items():
        print(f"  {in_english(facts[key].label):<{width}}  {accuracy.in_words(states)}")
    print(f"  {'All facts':<{width}}  {measured.together.in_words(states)}")
    for kind, accuracy in measured.evidence.items():
        if any(accuracy):
            print(f"  {_KINDS[kind]}: {accuracy.in_words(states)}")
    if measured.claims:
        share = measured.rejected / measured.claims
        print(f"  We rejected {measured.rejected} of {measured.claims} claims ({share:.0%}).")
        if any(measured.after_retry):
            print(f"  Facts that passed after a retry: {measured.after_retry.in_words(states)}")
