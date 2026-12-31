"""The language of the page, and of all that a model writes for it."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from boligradar.app.storage.language_store import LanguageStore
from boligradar.model import Language


class LanguageView(BaseModel):
    code: Language | None  # None until the user or the page chose one


class LanguageBody(BaseModel):
    code: Language


def language_routes(languages: LanguageStore) -> APIRouter:
    routes = APIRouter(prefix="/api/language")

    @routes.get("")
    def get_language() -> LanguageView:
        return LanguageView(code=languages.get())

    @routes.put("")
    def set_language(body: LanguageBody) -> LanguageView:
        languages.set(body.code)
        return get_language()

    return routes
