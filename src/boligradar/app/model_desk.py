"""Asks the model for the rest of the app: only when the user allows it, and with a record of each call."""

from __future__ import annotations

import json
import re
import threading
import time
from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import NamedTuple

from boligradar.app.database import Database
from boligradar.app.home_store import now
from boligradar.app.settings import ModelSettings
from boligradar.extraction.harness import (
    Account,
    Draft,
    Event,
    Fault,
    Harness,
    HarnessError,
    Question,
    Reply,
    Report,
    ignore,
)

_LEAST_NAME = 5  # characters of a name that no other word has by chance
_KNOWN_FOR = 60  # seconds that an answer about the account stays good


class Purpose(StrEnum):
    READING = "reading"
    PHOTOS = "photos"
    DOCUMENTS = "documents"
    ASSISTANT = "assistant"


class Versions(NamedTuple):
    """What a call can be compared by later."""

    prompt: str
    schema: str


class ModelOff(Exception):
    """The user has not switched the model on, or has done so for another account."""

    def __init__(self) -> None:
        super().__init__("The model is off. Switch it on under Model.")


class Total(NamedTuple):
    calls: int
    cost: Decimal


class ModelDesk:
    def __init__(
        self,
        database: Database,
        harness: Harness,
        settings: ModelSettings,
        clock: Callable[[], datetime] = now,
    ) -> None:
        self._database = database
        self._harness = harness
        self._settings = settings
        self._clock = clock
        self._lock = threading.Lock()
        self._account: tuple[float, Account] | None = None  # when we asked, and the answer

    @property
    def harness_name(self) -> str:
        return self._harness.name

    @property
    def reading_model(self) -> str:
        """The model that reads homes, from the settings."""
        return self._settings.reading

    def account(self) -> Account:
        """The account that would get the data. It can be a minute old, so it is for the page only.

        Raises HarnessError.
        """
        with self._lock:
            if self._account is None or time.monotonic() - self._account[0] > _KNOWN_FOR:
                return self._look()
            return self._account[1]

    def _look(self) -> Account:
        self._account = None
        self._account = time.monotonic(), self._harness.account()
        return self._account[1]

    def is_on(self) -> bool:
        """Whether the user has allowed the account that the page shows. Raises HarnessError."""
        return self._allows(self.account())

    def _allows(self, account: Account) -> bool:
        with self._database.connect() as db:
            row = db.execute("SELECT harness, provider, account FROM model_consent").fetchone()
        return row is not None and tuple(row) == (self._harness.name, *account)

    def switch_on(self, account: Account) -> bool:
        """Allow this account, which the user has seen. False when the program uses another one by now."""
        with self._lock:
            if account != self._look():
                return False
        with self._database.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO model_consent VALUES (1, ?, ?, ?, ?)",
                (self._harness.name, *account, self._clock().isoformat()),
            )
        return True

    def switch_off(self) -> None:
        with self._database.connect() as db:
            db.execute("DELETE FROM model_consent")

    def ask(
        self,
        purpose: Purpose,
        question: Question,
        versions: Versions,
        timeout: float = 120,
        report: Report = ignore,
        model: str | None = None,
    ) -> Reply:
        """Without a `model`, the settings name it.

        Raises ModelOff, HarnessError, and what `report` raises.
        """
        with self._lock:
            account = self._look()  # The user can have signed in to another one a moment ago.
        if not self._allows(account):
            raise ModelOff

        def checked(event: Event) -> None:
            if isinstance(event, Draft) and _is_named(account, event.text):
                raise _names_account()
            report(event)

        usual = self._settings.assistant if purpose is Purpose.ASSISTANT else self.reading_model
        model = model or usual
        started, cost = time.monotonic(), None
        fault: str | None = "stopped"
        try:
            reply = self._harness.run(question, model, timeout, checked)
            cost = reply.cost
            if _is_named(account, json.dumps(reply.answer, ensure_ascii=False)):
                raise _names_account()
            fault = None
            return reply
        except HarnessError as error:
            fault = error.fault
            raise
        finally:
            self._store(purpose, model, versions, time.monotonic() - started, cost, fault)

    def today(self) -> Total:
        """What the calls of today cost at list price, in dollars."""
        start = self._clock().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
        with self._database.connect() as db:
            rows = db.execute("SELECT at, cost FROM model_calls ORDER BY id DESC LIMIT 5000").fetchall()
        costs = [row["cost"] for row in rows if datetime.fromisoformat(row["at"]) >= start]
        return Total(len(costs), sum((Decimal(cost) for cost in costs if cost), Decimal(0)))

    def _store(
        self,
        purpose: Purpose,
        model: str,
        versions: Versions,
        seconds: float,
        cost: Decimal | None,
        fault: str | None,
    ) -> None:
        with self._database.connect() as db:
            db.execute(
                """INSERT INTO model_calls
                    (at, purpose, harness, model, prompt_version, schema_version, seconds, cost, fault)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    self._clock().isoformat(),
                    purpose,
                    self._harness.name,
                    model,
                    *versions,
                    round(seconds, 2),
                    None if cost is None else str(cost),
                    fault,
                ),
            )


def _is_named(account: Account, text: str) -> bool:
    """Whether a text names the account. A short name, or that of the provider, is a word like any other."""
    name = account.name.casefold()
    if name == account.provider.casefold() or ("@" not in name and len(name) < _LEAST_NAME):
        return False
    return re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text.casefold()) is not None


def _names_account() -> HarnessError:
    """Claude Code tells the model the email address of the account."""
    return HarnessError(Fault.BAD_REPLY, "The answer named your account, so Boligradar did not keep it.")
