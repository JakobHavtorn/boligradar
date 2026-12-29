"""The endpoints to ask the model about a home."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints

from boligradar.app.home_store import HomeStore
from boligradar.app.model_desk import ModelOff
from boligradar.app.question_desk import Busy, Exchange, QuestionDesk
from boligradar.app.search_store import SearchStore
from boligradar.extraction.harness import HarnessError
from boligradar.model import Home


class QuestionBody(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2_000)]
    is_private_open: bool  # whether the model may get the budget, places, notes and ratings


def question_routes(searches: SearchStore, homes: HomeStore, desk: QuestionDesk) -> APIRouter:
    routes = APIRouter(prefix="/api/searches/{search_id}/homes/{home_id}/question")

    def find(search_id: int, home_id: int) -> Home:
        home = homes.get(home_id)
        if searches.get(search_id) is None or home is None:
            raise HTTPException(404, "There is no such home.")
        return home

    @routes.get("")
    def get_answer(search_id: int, home_id: int) -> Exchange | None:
        """The last question with its answer, as far as it is there."""
        return desk.latest(search_id, find(search_id, home_id).id)

    @routes.post("", status_code=202)
    def ask(search_id: int, home_id: int, body: QuestionBody) -> None:
        home = find(search_id, home_id)
        try:
            desk.ask(home, search_id, body.text, is_private_open=body.is_private_open)
        except (Busy, ModelOff, HarnessError) as error:
            raise HTTPException(409, str(error)) from error

    @routes.delete("", status_code=204)
    def stop(search_id: int, home_id: int) -> None:
        desk.stop(search_id, find(search_id, home_id).id)

    return routes
