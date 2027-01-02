"""The endpoints of the page about keys. A key comes in here, and never goes out."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, SecretStr

from boligradar.app.keys import Key, KeyDesk, KeyProblem
from boligradar.model import TextKey, sentence
from boligradar.registers.datafordeler import KeyState


class NewKeyView(BaseModel):
    state: KeyState
    tail: str | None


class KeyView(BaseModel):
    id: str
    name: str
    without: str  # what does not work without it
    cost: str
    account_url: str
    guide_url: str
    steps: list[str]
    wait: str | None  # what to know just after making one
    asks_made: bool  # whether the day when it was made tells when it ends
    state: KeyState
    tail: str | None  # the last characters. The page never gets more of it.
    added: datetime | None
    made: date | None
    worked: datetime | None
    ends: date | None
    is_ending: bool
    is_hidden: bool
    new: NewKeyView | None  # a key that waits to replace this one

    @classmethod
    def of(cls, key: Key) -> KeyView:
        kind = key.kind
        return cls(
            id=kind.id,
            name=kind.name,
            without=kind.without,
            cost=kind.cost,
            account_url=kind.account_url,
            guide_url=kind.guide_url,
            steps=list(kind.steps),
            wait=kind.wait,
            asks_made=kind.lasts_years is not None,
            state=key.state,
            tail=key.tail,
            added=key.added,
            made=key.made,
            worked=key.worked,
            ends=key.ends,
            is_ending=key.is_ending,
            is_hidden=key.is_hidden,
            new=NewKeyView(state=key.new.state, tail=key.new.tail) if key.new else None,
        )


class AddedKey(BaseModel):
    key: SecretStr = SecretStr("")  # An error or a log shows only stars.
    made: date | None = None


class Made(BaseModel):
    made: date


def key_routes(desk: KeyDesk) -> APIRouter:
    routes = APIRouter(prefix="/api/keys")

    def answer(work: Callable[[], Key]) -> KeyView:
        try:
            return KeyView.of(work())
        except KeyError:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_KEY)) from None
        except KeyProblem as problem:
            raise HTTPException(422, problem.why) from None

    @routes.get("")
    def get_keys() -> list[KeyView]:
        return [KeyView.of(one) for one in desk.all()]

    @routes.put("/{id}")
    def add_key(id: str, added: AddedKey) -> KeyView:
        return answer(lambda: desk.add(id, added.key.get_secret_value(), added.made))

    @routes.delete("/{id}")
    def remove_key(id: str) -> KeyView:
        return answer(lambda: desk.remove(id))

    @routes.post("/{id}/test")
    def test_key(id: str) -> KeyView:
        return answer(lambda: desk.test(id))

    @routes.put("/{id}/made")
    def set_made(id: str, body: Made) -> KeyView:
        return answer(lambda: desk.set_made(id, body.made))

    @routes.post("/{id}/hide")
    def hide_notice(id: str) -> KeyView:
        return answer(lambda: desk.hide(id))

    @routes.post("/{id}/new")
    def use_new_key(id: str) -> KeyView:
        return answer(lambda: desk.use_new(id))

    @routes.delete("/{id}/new")
    def drop_new_key(id: str) -> KeyView:
        return answer(lambda: desk.drop_new(id))

    return routes
