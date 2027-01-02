"""The endpoints that switch the model on and off."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from boligradar.app.reading.model_desk import Choice, ModelDesk, NoSuchChoice
from boligradar.extraction.harness import Account, Fault, HarnessError
from boligradar.model import Sentence, TextKey, sentence


class AccountView(BaseModel):
    provider: str
    name: str


class Consent(AccountView):
    """The account that the page showed. Without a sign-in, it is the one of now."""

    sign_in: str | None = None
    reading: str = ""
    assistant: str = ""


class OfferView(BaseModel):
    sign_in: str
    harness: str
    account: AccountView
    reading: str  # empty when the user has to choose a model
    assistant: str
    models: list[str]


class ModelView(BaseModel):
    sign_in: str  # which one of the accounts on this computer
    harness: str
    account: AccountView | None  # None when the program cannot be used
    is_on: bool
    fault: Fault | None
    problem: Sentence | None  # why it cannot be used
    until: datetime | None
    reading: str  # the model that reads homes
    assistant: str
    calls_today: int
    cost_today: float  # in dollars, at list price


def model_routes(desk: ModelDesk) -> APIRouter:
    routes = APIRouter(prefix="/api/model")

    @routes.get("")
    def get_model() -> ModelView:
        account, is_on, error = None, False, None
        try:
            account, is_on = desk.account(), desk.is_on()
        except HarnessError as raised:
            error = raised
        today, chosen = desk.today(), desk.chosen()
        return ModelView(
            sign_in=chosen.id,
            harness=chosen.harness.name,
            account=account and AccountView(**account._asdict()),
            is_on=is_on,
            fault=error and error.fault,
            problem=error.why if error else None,
            until=error and error.until,
            reading=chosen.reading,
            assistant=chosen.assistant,
            calls_today=today.calls,
            cost_today=float(today.cost),
        )

    @routes.get("/accounts")
    def get_accounts() -> list[OfferView]:
        """The accounts on this computer that the user can choose. It takes some seconds."""
        return [
            OfferView(
                **offer.choice._asdict(),
                harness=offer.harness,
                account=AccountView(**offer.account._asdict()),
                models=list(offer.models),
            )
            for offer in desk.offers()
        ]

    @routes.put("/consent")
    def switch_on(body: Consent) -> ModelView:
        """The user allows the account that the page showed, and chooses it."""
        choice = Choice(body.sign_in, body.reading, body.assistant) if body.sign_in else None
        try:
            is_same = desk.switch_on(Account(body.provider, body.name), choice)
        except NoSuchChoice as error:
            raise HTTPException(409, error.why) from error
        except HarnessError as error:
            raise HTTPException(503, error.why) from error
        if not is_same:
            raise HTTPException(409, sentence(TextKey.ERROR_OTHER_ACCOUNT))
        return get_model()

    @routes.delete("/consent")
    def switch_off() -> ModelView:
        desk.switch_off()
        return get_model()

    return routes
