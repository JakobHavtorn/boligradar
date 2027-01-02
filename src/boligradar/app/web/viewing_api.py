"""The endpoints to prepare a viewing."""

from __future__ import annotations

import re
from datetime import datetime

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from boligradar.app.assistant.viewing_desk import AlreadyPreparing, Preparation, ViewingDesk
from boligradar.app.assistant.viewing_page import ONLY_TEXT, write_page
from boligradar.app.reading.model_desk import ModelOff
from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.extraction.briefing import AgentQuestion
from boligradar.extraction.harness import HarnessError
from boligradar.model import Home, TextKey, sentence


class PrepareBody(BaseModel):
    is_private_open: bool  # whether the model may get the limits, wishes and places


class PreparationView(BaseModel):
    at: datetime
    is_old: bool  # whether the data has changed since
    is_private_open: bool
    reasons_for: int
    reasons_against: int
    disagreements: int
    questions: list[AgentQuestion]

    @classmethod
    def of(cls, made: Preparation, *, is_old: bool) -> PreparationView:
        notes = made.briefing
        return cls(
            at=made.at,
            is_old=is_old,
            is_private_open=made.is_private_open,
            reasons_for=len(notes.reasons_for),
            reasons_against=len(notes.reasons_against),
            disagreements=len(notes.disagreements),
            questions=notes.questions,
        )


def viewing_routes(searches: SearchStore, homes: HomeStore, desk: ViewingDesk) -> APIRouter:
    routes = APIRouter(prefix="/api/searches/{search_id}/homes/{home_id}/viewing")

    def find(search_id: int, home_id: int) -> Home:
        home = homes.get(home_id)
        if searches.get(search_id) is None or home is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_HOME))
        return home

    @routes.get("")
    def get_viewing(search_id: int, home_id: int) -> PreparationView | None:
        home = find(search_id, home_id)
        made = desk.last(search_id, home.id)
        return PreparationView.of(made, is_old=desk.is_old(home, search_id, made)) if made else None

    @routes.post("")
    def prepare(search_id: int, home_id: int, body: PrepareBody) -> PreparationView:
        """Waits for the model, so it can take some minutes."""
        home = find(search_id, home_id)
        try:
            made = desk.prepare(home, search_id, is_private_open=body.is_private_open)
        except (AlreadyPreparing, ModelOff, HarnessError) as error:
            raise HTTPException(409, error.why) from error
        return PreparationView.of(made, is_old=False)

    @routes.get("/page")
    def get_page(search_id: int, home_id: int, as_file: bool = False) -> HTMLResponse:
        """The page to print, or to put on a phone, in the language that the user chose."""
        made = desk.last(search_id, find(search_id, home_id).id)
        if made is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_VIEWING))
        headers = {"Content-Security-Policy": ONLY_TEXT}
        if as_file:
            name = re.sub(r"[^a-z0-9]+", "-", made.title.casefold()).strip("-")
            headers["Content-Disposition"] = f'attachment; filename="viewing-{name}.html"'
        return HTMLResponse(write_page(made, desk.language()), headers=headers)

    return routes
