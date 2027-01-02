"""What the page of a home shows about its documents."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime

from pydantic import BaseModel

from boligradar.app.reading.document_desk import DocumentProgress
from boligradar.documents import DOCUMENT_TYPES
from boligradar.model import (
    DocumentKind,
    Finding,
    Home,
    HomeDocument,
    ReportPart,
    Sentence,
    Unread,
)


class GradeView(BaseModel):
    label: Sentence
    is_most_serious: bool
    is_seen: bool  # whether the model saw it in a picture, so it is less certain


class FindingView(BaseModel):
    about: str
    quote: str
    page: int
    is_seen: bool  # whether the quote comes from a picture, so nothing proves it
    grade: GradeView | None  # None when the document states none that we can prove


class UnreadView(BaseModel):
    reason: Unread
    pages: list[int]


class DocumentReadingView(BaseModel):
    at: datetime
    model: str
    has_pictures: bool
    # In the order of the grades with the most serious first, or else of the topics.
    findings: list[FindingView]
    unread: list[UnreadView]
    unproven: list[int]  # the pages with a finding that had no real quote


class DocumentView(BaseModel):
    id: int
    kind: DocumentKind
    label: Sentence
    name: str
    added: datetime
    pages: int
    url: str | None  # where the tool fetched it. None when the user added it
    has_grades: bool
    advice: Sentence  # the kind of advice that the findings are not
    is_reading: bool
    pages_read: int  # by now
    problem: Sentence | None
    reading: DocumentReadingView | None
    period_start: date | None  # the period in which a report is valid, as page 1 states it
    period_end: date | None
    part: ReportPart | None  # for the report of an apartment
    is_replaced: bool  # a newer report of the same kind and part counts instead

    @classmethod
    def all_of(cls, home: Home, progress: Callable[[int], DocumentProgress]) -> list[DocumentView]:
        return [cls._of(one, progress(one.id), one.id in home.replaced) for one in home.documents]

    @classmethod
    def _of(cls, document: HomeDocument, progress: DocumentProgress, is_replaced: bool) -> DocumentView:
        type_, reading = DOCUMENT_TYPES[document.kind], document.reading
        return cls(
            period_start=document.period_start,
            period_end=document.period_end,
            part=document.part,
            is_replaced=is_replaced,
            id=document.id,
            kind=document.kind,
            label=type_.label,
            name=document.name,
            added=document.added,
            pages=document.pages,
            url=document.url,
            has_grades=bool(type_.grades),
            advice=type_.advice,
            is_reading=progress.is_reading,
            pages_read=progress.pages,
            problem=progress.problem,
            reading=reading
            and DocumentReadingView(
                at=reading.at,
                model=reading.model,
                has_pictures=reading.has_pictures,
                findings=_findings(document),
                unread=[
                    UnreadView(
                        reason=reason, pages=[page for page, one in reading.unread.items() if one is reason]
                    )
                    for reason in dict.fromkeys(reading.unread.values())
                ],
                unproven=list(reading.unproven),
            ),
        )


def _findings(document: HomeDocument) -> list[FindingView]:
    type_ = DOCUMENT_TYPES[document.kind]
    # A remark can be in either language: one from before keeps the language of its reading.
    names = [one.value for one in type_.grades] or [
        label for one in type_.topics for label in (one.label, one.danish)
    ]
    found = document.reading.findings if document.reading else ()

    def place(one: Finding) -> tuple[int, int]:
        name = one.grade if type_.grades else one.about
        # A grade that we do not know can be the most serious one, so it comes first.
        return names.index(name) if name in names else -1, one.page

    ranked = sorted(found, key=place)
    return [
        FindingView(
            about=one.about,
            quote=one.quote,
            page=one.page,
            is_seen=one.is_seen,
            grade=GradeView(
                label=grade.label, is_most_serious=grade.is_most_serious, is_seen=one.is_grade_seen
            )
            if (grade := type_.grade(one.grade))
            else None,
        )
        for one in ranked
    ]
