"""The endpoint that tells the page whether the key for the address service works."""

from __future__ import annotations

from typing import Protocol

from fastapi import APIRouter
from pydantic import BaseModel

from boligradar.app.collector import Collector
from boligradar.registers.bifrost import KeyState

# After the login, the menu has "API-nøgler".
_ACCOUNT = "https://dataforsyningen.dk/profile"
_GUIDE = "https://docs.dataforsyningen.dk/brugerstyring/brugerkonto#opret-en-api-nøgle"


class KeyCheck(Protocol):
    def key_state(self, *, try_now: bool = False) -> KeyState: ...


class KeyView(BaseModel):
    state: KeyState
    account_url: str = _ACCOUNT  # where the user renews a key
    guide_url: str = _GUIDE  # how to get a key


def key_routes(key: KeyCheck, collector: Collector) -> APIRouter:
    routes = APIRouter(prefix="/api/address-key")

    @routes.get("")
    def get_state() -> KeyView:
        return KeyView(state=key.key_state())

    @routes.post("/check")
    def check_again() -> KeyView:
        """Try the key now, because the user renewed it. When it works, look up what had to wait."""
        state = key.key_state(try_now=True)
        if state is KeyState.WORKS:
            collector.look_up()
        return KeyView(state=state)

    return routes
