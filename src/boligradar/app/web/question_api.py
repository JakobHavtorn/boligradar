"""The endpoints to ask the model about homes."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, StringConstraints

from boligradar.app.assistant.question_desk import Busy, QuestionDesk
from boligradar.app.reading.model_desk import ModelOff
from boligradar.app.storage.exchange_store import ALL_SEARCHES, About, AnswerState, Exchange
from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.extraction.answering import Part, QuestionForAgent
from boligradar.extraction.harness import HarnessError
from boligradar.model import Sentence, TextKey, sentence


class QuestionBody(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2_000)]
    is_private_open: bool  # whether the model may get the budget, places, notes and assessments


class ExchangeView(BaseModel):
    question: str
    at: datetime
    is_private_open: bool
    state: AnswerState
    problem: Sentence | None
    looked_up: list[str]  # the tools, in the order of their first use
    parts: list[Part]
    remarks: list[str]  # how many homes state a fact
    question_for_agent: QuestionForAgent | None
    follow_ups: list[str]  # what the household can ask next
    model: str | None
    is_old: bool  # whether the data that the answer rests on has changed since

    @classmethod
    def of(cls, exchange: Exchange, *, is_old: bool) -> ExchangeView:
        return cls(
            **exchange.model_dump(exclude={"looked_up"}),
            looked_up=list(dict.fromkeys(one.tool for one in exchange.looked_up)),
            is_old=is_old,
        )


def question_routes(searches: SearchStore, homes: HomeStore, desk: QuestionDesk) -> APIRouter:
    routes = APIRouter()

    def of_search(search_id: int) -> About:
        if searches.get(search_id) is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_SEARCH))
        return About(search_id)

    def of_home(search_id: int, home_id: int) -> About:
        home = homes.get(home_id)
        if searches.get(search_id) is None or home is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_HOME))
        return About(search_id, home.id)

    routes.include_router(_conversation(desk, lambda: ALL_SEARCHES), prefix="/api/questions")
    routes.include_router(_conversation(desk, of_search), prefix="/api/searches/{search_id}/questions")
    routes.include_router(
        _conversation(desk, of_home), prefix="/api/searches/{search_id}/homes/{home_id}/questions"
    )
    return routes


def _conversation(desk: QuestionDesk, find: Callable[..., About]) -> APIRouter:
    """`find` reads the path, and raises 404 when there is nothing to ask about."""
    routes, found = APIRouter(), Depends(find)

    @routes.get("")
    def get_conversation(about: About = found) -> list[ExchangeView]:
        """All questions with their answers. The last answer can still grow."""
        return [ExchangeView.of(one, is_old=desk.is_old(about, one)) for one in desk.conversation(about)]

    @routes.post("", status_code=202)
    def ask(body: QuestionBody, about: About = found) -> None:
        try:
            desk.ask(about, body.text, is_private_open=body.is_private_open)
        except (Busy, ModelOff, HarnessError) as error:
            raise HTTPException(409, error.why) from error

    @routes.delete("", status_code=204)
    def delete_conversation(about: About = found) -> None:
        desk.delete(about)

    @routes.delete("/current", status_code=204)
    def stop(about: About = found) -> None:
        desk.stop(about)

    return routes
