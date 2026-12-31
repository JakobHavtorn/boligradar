"""The endpoint that turns a description into limits and wishes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints

from boligradar.app.assistant.suggestions import LeftToUser, NotExpressible, Suggestion, suggest
from boligradar.app.reading.model_desk import ModelDesk, ModelOff
from boligradar.app.storage.language_store import LanguageStore
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.extraction.harness import HarnessError
from boligradar.search.search import Limit, Search, Wish


class Description(BaseModel):
    """What the user wants, and what the search on the page has now."""

    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=2_000)]
    must: tuple[Limit, ...] = ()
    wishes: tuple[Wish, ...] = ()


class SuggestionsView(BaseModel):
    suggestions: list[Suggestion]
    not_expressible: list[NotExpressible]
    left_to_user: list[LeftToUser]
    refused: int  # suggestions that did not pass the check


def suggestion_routes(questions: OwnQuestionStore, model: ModelDesk, languages: LanguageStore) -> APIRouter:
    routes = APIRouter(prefix="/api/suggestions")

    @routes.post("")
    def suggest_criteria(body: Description) -> SuggestionsView:
        """Changes nothing. It answers after the model, so it can take a minute."""
        search = Search(name="Description", must=body.must, wishes=body.wishes)
        try:
            found = suggest(body.text, search, questions.fields(), model, languages.get())
        except (ModelOff, HarnessError) as error:
            raise HTTPException(409, str(error)) from error
        return SuggestionsView(**found._asdict())

    return routes
