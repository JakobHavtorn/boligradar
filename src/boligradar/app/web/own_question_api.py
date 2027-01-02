"""The endpoints for the questions that the household asks of every home."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints

from boligradar.app.reading.auto_reader import AutoReader
from boligradar.app.reading.photo_desk import PhotoDesk
from boligradar.app.reading.reading_desk import texts_of, to_read
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.reading_store import ReadingStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.facts import own_fact
from boligradar.model import Sentence, Status, TextKey, in_english, sentence
from boligradar.search.similar import similar_fields

MOST_QUESTIONS = 20  # Each of them makes every reading a little longer.


class NewQuestion(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=200)]


class OwnQuestionView(BaseModel):
    """A question, with the answers of the homes for sale that a search asks for."""

    key: str  # of its field
    name: Sentence  # what the household calls it
    text: str
    # Homes for sale, in all searches together.
    yes: int
    no: int
    not_stated: int
    waiting: int  # homes with a text that nobody has read with this question


class SimilarFields(BaseModel):
    labels: list[Sentence]


def own_question_routes(
    questions: OwnQuestionStore,
    searches: SearchStore,
    homes: HomeStore,
    readings: ReadingStore,
    photos: PhotoDesk,
    auto: AutoReader,
) -> APIRouter:
    routes = APIRouter(prefix="/api/own-questions")

    @routes.get("")
    def list_questions() -> list[OwnQuestionView]:
        own = questions.all()
        if not own:
            return []
        followed = searches.followed(home for home in homes.all() if home.status is Status.FOR_SALE)
        read = readings.of_listings(listing.id for home in followed for listing in home.listings)
        views = []
        for key, question in own.items():
            answers = [home.facts[key].value for home in followed if key in home.facts]
            unknown = [home for home in followed if key not in home.facts]
            unseen = photos.unseen(unknown, {key: question})
            unanswered = [
                home for home in unknown if home.id in unseen or home.is_looked_for(key) or texts_of(home)
            ]
            waiting = sum(
                home.id in unseen or bool(to_read(home, read, {key: question})) for home in unanswered
            )
            views.append(
                OwnQuestionView(
                    key=key,
                    name=question.label,
                    text=question.ask,
                    yes=answers.count(True),
                    no=answers.count(False),
                    not_stated=len(unanswered) - waiting,
                    waiting=waiting,
                )
            )
        return views

    @routes.post("", status_code=201)
    def add(body: NewQuestion) -> None:
        own, question = questions.all(), own_fact(body.name, body.text)
        if question.key in own:
            raise HTTPException(409, sentence(TextKey.ERROR_ALREADY_ASK, in_english(own[question.key].label)))
        taken = {in_english(field.label).casefold() for field in questions.fields().values()}
        if in_english(question.label).casefold() in taken:
            raise HTTPException(409, sentence(TextKey.ERROR_NAME_TAKEN, in_english(question.label)))
        if len(own) >= MOST_QUESTIONS:
            raise HTTPException(409, sentence(TextKey.ERROR_MOST_QUESTIONS, str(MOST_QUESTIONS)))
        questions.add(question, now())
        auto.wake()

    @routes.get("/similar")
    def find_similar(text: str) -> SimilarFields:
        """The values that Boligradar already has, and that are about the same thing."""
        return SimilarFields(labels=similar_fields(text))

    @routes.delete("/{key}", status_code=204)
    def remove(key: str) -> None:
        """Also from the searches that use it. The page names them first."""
        questions.remove(key)

    return routes
