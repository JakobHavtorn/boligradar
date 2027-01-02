"""The endpoints of the page on which a person labels a home."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from boligradar.app.reading.measure_desk import MeasureDesk
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.label_store import Material, Medium
from boligradar.app.storage.photo_files import PhotoFiles
from boligradar.facts import FactKind, FactType, fits
from boligradar.model import CitedFinding, FactValue, Home, Sentence, TextKey, in_english, sentence


class ChoiceView(BaseModel):
    value: str
    meaning: str


class QuestionView(BaseModel):
    key: str
    label: Sentence
    ask: str
    kind: FactKind
    options: list[ChoiceView]
    # A photo can often show only a yes, because what it does not show can still be there.
    can_be_no: bool


class PictureView(BaseModel):
    path: str | None  # None when we no longer have the file
    caption: str | None


class LabelFindingView(BaseModel):
    """A finding of a report, as the label page shows it beside the person's answer."""

    id: str
    kind: str  # such as "condition"
    page: int
    about: str
    grade: str | None


class LabelPartView(BaseModel):
    """One home to label: its texts, its photos and its findings, with one answer per fact."""

    medium: Medium
    version: str  # changes with the texts, the photos or the findings
    texts: list[TextView]
    photos: list[PictureView]
    findings: list[LabelFindingView]
    questions: list[QuestionView]
    label: Mapping[str, FactValue | None] | None  # what a person says. None in it means "not stated".
    model: Mapping[str, FactValue] | None  # what a model read here for the home


class TextView(BaseModel):
    """One text of the home, by the id that a model cites."""

    id: str
    source: str
    text: str


class LabelView(BaseModel):
    home: int
    street: str
    parts: list[LabelPartView]
    labelled: int  # how many homes have a label
    next: int | None  # another home to label
    has_old_label: bool  # a label of the old text or photo parts, which no longer counts


class LabelBody(BaseModel):
    version: str
    facts: dict[str, FactValue | None]


def label_routes(homes: HomeStore, desk: MeasureDesk, files: PhotoFiles) -> APIRouter:
    routes = APIRouter(prefix="/api/homes/{home_id}/labels")

    def find(home_id: int) -> Home:
        home = homes.get(home_id)
        if home is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_HOME))
        return home

    @routes.get("")
    def show(home_id: int) -> LabelView:
        home = find(home_id)
        return LabelView(
            home=home.id,
            street=home.address.street,
            parts=[_part(home, one, desk, files) for one in desk.materials(home)],
            labelled=len({one.home_id for one in desk.labels.all()}),
            next=desk.next_home(besides=home.id),
            has_old_label=any(
                one.home_id == home.id and one.material.medium is not Medium.HOME for one in desk.labels.all()
            ),
        )

    @routes.put("/{medium}", status_code=204)
    def label(home_id: int, medium: Medium, body: LabelBody) -> None:
        home = find(home_id)
        material = next((one for one in desk.materials(home) if one.medium is medium), None)
        if material is None or _version(material) != body.version:
            raise HTTPException(409, sentence(TextKey.ERROR_LISTING_CHANGED))
        facts = desk.facts(home.home_type, medium)
        if body.facts.keys() != facts.keys():
            raise HTTPException(422, sentence(TextKey.ERROR_LABEL_MUST_FIT))
        for key, value in body.facts.items():
            if value is not None and not fits(facts[key], value):
                raise HTTPException(422, sentence(TextKey.ERROR_FACT_VALUE, in_english(facts[key].label)))
        desk.labels.label(material, body.facts, now())

    return routes


def _part(home: Home, material: Material, desk: MeasureDesk, files: PhotoFiles) -> LabelPartView:
    label = desk.labels.of(material)
    facts = desk.facts(home.home_type, material.medium)
    texts, photos, findings = material.home
    sources = home.reading.sources if home.reading else {}
    return LabelPartView(
        medium=material.medium,
        version=_version(material),
        texts=[TextView(id=id_, source=sources.get(id_, ""), text=text) for id_, text in texts.items()],
        photos=[PictureView(path=files.path_of(photo.url), caption=photo.caption) for photo in photos],
        findings=[_finding(one) for one in findings],
        questions=[_question(one) for one in facts.values()],
        label=label,
        model=None if label is None else _read(home),
    )


def _finding(one: CitedFinding) -> LabelFindingView:
    return LabelFindingView(id=one.id, kind=one.kind.value, page=one.page, about=one.about, grade=one.grade)


def _read(home: Home) -> Mapping[str, FactValue]:
    """What the model read in this home, for the facts that the label asks."""
    reading = home.reading
    return {key: one.value for key, one in reading.found.facts.items()} if reading else {}


def _question(fact: FactType) -> QuestionView:
    """One answer per fact, from all the sources together, exactly as the model must weigh them."""
    sight = fact.in_photos
    return QuestionView(
        key=fact.key,
        label=fact.label,
        ask=fact.ask,
        kind=fact.kind,
        options=[ChoiceView(value=one.value, meaning=one.meaning) for one in fact.options],
        can_be_no=fact.in_text or bool(sight and sight.can_show_no),
    )


def _version(material: Material) -> str:
    return hashlib.sha256(material.content.encode()).hexdigest()[:16]
