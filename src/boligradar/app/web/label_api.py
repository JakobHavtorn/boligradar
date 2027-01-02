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
from boligradar.model import FactValue, Home, Sentence, TextKey, in_english, sentence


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


class LabelPartView(BaseModel):
    """One text or some photos to label. What the model says stays out until there is a label."""

    medium: Medium
    version: str  # changes with the text or the photos
    text: str | None
    photos: list[PictureView]
    questions: list[QuestionView]
    label: Mapping[str, FactValue | None] | None  # what a person says. None in it means "not stated".
    model: Mapping[str, FactValue] | None  # what a model read here for the home


class LabelView(BaseModel):
    home: int
    street: str
    parts: list[LabelPartView]
    labelled: int  # how many homes have a label
    next: int | None  # another home to label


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
    is_text = material.medium is Medium.TEXT
    return LabelPartView(
        medium=material.medium,
        version=_version(material),
        text=material.content if is_text else None,
        photos=[]
        if is_text
        else [PictureView(path=files.path_of(photo.url), caption=photo.caption) for photo in material.photos],
        questions=[_question(one, material.medium) for one in facts.values()],
        label=label,
        model=None if label is None else _read(home, material),
    )


def _read(home: Home, material: Material) -> Mapping[str, FactValue]:
    listing = next(one for one in home.listings if one.id == material.listing_id)
    reading = listing.reading if material.medium is Medium.TEXT else listing.photo_reading
    return {key: one.value for key, one in reading.found.facts.items()} if reading else {}


def _question(fact: FactType, medium: Medium) -> QuestionView:
    sight = fact.in_photos if medium is Medium.PHOTOS else None
    return QuestionView(
        key=fact.key,
        label=fact.label,
        ask=sight.ask if sight else fact.ask,
        kind=fact.kind,
        options=[ChoiceView(value=one.value, meaning=one.meaning) for one in fact.options],
        can_be_no=sight is None or sight.can_show_no,
    )


def _version(material: Material) -> str:
    return hashlib.sha256(material.content.encode()).hexdigest()[:16]
