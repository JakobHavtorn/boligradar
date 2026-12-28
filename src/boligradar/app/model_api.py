"""The endpoints that switch the model on and off."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from boligradar.app.model_desk import ModelDesk
from boligradar.app.settings import ModelSettings
from boligradar.extraction.harness import Account, Fault, HarnessError


class AccountView(BaseModel):
    provider: str
    name: str


class ModelView(BaseModel):
    harness: str
    account: AccountView | None  # None when the program cannot be used
    is_on: bool
    fault: Fault | None
    problem: str | None  # why it cannot be used
    until: datetime | None
    reading: str  # the model that reads homes
    assistant: str
    calls_today: int
    cost_today: float  # in dollars, at list price


def model_routes(desk: ModelDesk, settings: ModelSettings) -> APIRouter:
    routes = APIRouter(prefix="/api/model")

    @routes.get("")
    def get_model() -> ModelView:
        account, is_on, error = None, False, None
        try:
            account, is_on = desk.account(), desk.is_on()
        except HarnessError as raised:
            error = raised
        today = desk.today()
        return ModelView(
            harness=desk.harness_name,
            account=account and AccountView(**account._asdict()),
            is_on=is_on,
            fault=error and error.fault,
            problem=str(error) if error else None,
            until=error and error.until,
            reading=settings.reading,
            assistant=settings.assistant,
            calls_today=today.calls,
            cost_today=float(today.cost),
        )

    @routes.put("/consent")
    def switch_on(body: AccountView) -> ModelView:
        """The user allows the account that the page showed."""
        try:
            is_same = desk.switch_on(Account(body.provider, body.name))
        except HarnessError as error:
            raise HTTPException(503, str(error)) from error
        if not is_same:
            raise HTTPException(409, "The program uses another account now. Look at it, and decide again.")
        return get_model()

    @routes.delete("/consent")
    def switch_off() -> ModelView:
        desk.switch_off()
        return get_model()

    return routes
