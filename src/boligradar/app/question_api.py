"""The endpoints to ask the model about a home."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints

from boligradar.app.exchange_store import Exchange, State
from boligradar.app.home_store import HomeStore
from boligradar.app.model_desk import ModelOff
from boligradar.app.question_desk import Busy, QuestionDesk
from boligradar.app.search_store import SearchStore
from boligradar.extraction.answering import Part
from boligradar.extraction.harness import HarnessError
from boligradar.model import Home


class QuestionBody(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2_000)]
    is_private_open: bool  # whether the model may get the budget, places, notes and ratings


class ExchangeView(BaseModel):
    question: str
    at: datetime
    is_private_open: bool
    state: State
    problem: str | None
    looked_up: list[str]  # the tools, in the order of their first use
    parts: list[Part]
    question_for_agent: str | None
    model: str | None
    is_old: bool  # whether the data that the answer rests on has changed since

    @classmethod
    def of(cls, exchange: Exchange, *, is_old: bool) -> ExchangeView:
        return cls(
            **exchange.model_dump(exclude={"fingerprint", "looked_up"}),
            looked_up=list(dict.fromkeys(one.tool for one in exchange.looked_up)),
            is_old=is_old,
        )


def question_routes(searches: SearchStore, homes: HomeStore, desk: QuestionDesk) -> APIRouter:
    routes = APIRouter(prefix="/api/searches/{search_id}/homes/{home_id}/questions")

    def find(search_id: int, home_id: int) -> Home:
        home = homes.get(home_id)
        if searches.get(search_id) is None or home is None:
            raise HTTPException(404, "There is no such home.")
        return home

    @routes.get("")
    def get_conversation(search_id: int, home_id: int) -> list[ExchangeView]:
        """All questions with their answers. The last answer can still grow."""
        home = find(search_id, home_id)
        return [
            ExchangeView.of(one, is_old=desk.is_old(search_id, home.id, one))
            for one in desk.conversation(search_id, home.id)
        ]

    @routes.post("", status_code=202)
    def ask(search_id: int, home_id: int, body: QuestionBody) -> None:
        home = find(search_id, home_id)
        try:
            desk.ask(home, search_id, body.text, is_private_open=body.is_private_open)
        except (Busy, ModelOff, HarnessError) as error:
            raise HTTPException(409, str(error)) from error

    @routes.delete("", status_code=204)
    def delete_conversation(search_id: int, home_id: int) -> None:
        desk.delete(search_id, find(search_id, home_id).id)

    @routes.delete("/current", status_code=204)
    def stop(search_id: int, home_id: int) -> None:
        desk.stop(search_id, find(search_id, home_id).id)

    return routes
