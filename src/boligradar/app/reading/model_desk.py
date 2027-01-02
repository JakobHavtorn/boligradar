"""Asks the model for the rest of the app: only when the user allows it, and with a record of each call."""

from __future__ import annotations

import json
import re
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import NamedTuple

from boligradar.app.reading.sign_ins import SignIn, SignIns
from boligradar.app.storage.database import Database
from boligradar.app.storage.home_store import now
from boligradar.app.storage.reading_store import Versions
from boligradar.extraction.harness import (
    Account,
    Draft,
    Event,
    Fault,
    HarnessError,
    Question,
    Reply,
    Report,
    ignore,
)
from boligradar.model import Sentence, TextKey, in_english, sentence

_LEAST_NAME = 5  # characters of a name that no other word has by chance
_KNOWN_FOR = 60  # seconds that an answer about the account stays good


class Purpose(StrEnum):
    READING = "reading"
    PHOTOS = "photos"
    DOCUMENTS = "documents"
    ASSISTANT = "assistant"


_WHY = sentence(TextKey.ERROR_MODEL_OFF)


class ModelOff(Exception):
    """The user has not switched the model on, or has done so for another account."""

    def __init__(self) -> None:
        super().__init__(in_english(_WHY))
        self.why = _WHY


class NoSuchChoice(Exception):
    """The page names a sign-in or a model that is not on this computer. `why` is for the user."""

    def __init__(self, why: Sentence) -> None:
        super().__init__(in_english(why))
        self.why = why


class Choice(NamedTuple):
    sign_in: str  # its id
    reading: str
    assistant: str


class Offer(NamedTuple):
    """An account that the user can allow."""

    choice: Choice  # with the models that are set now. Empty when the user has to choose them
    harness: str
    account: Account
    models: tuple[str, ...]


class Total(NamedTuple):
    calls: int
    cost: Decimal


class ModelDesk:
    def __init__(
        self,
        database: Database,
        sign_ins: SignIns,
        clock: Callable[[], datetime] = now,
    ) -> None:
        self._database = database
        self._sign_ins = sign_ins
        self._clock = clock
        self._lock = threading.Lock()
        # The sign-in that we asked about, when, and the answer.
        self._account: tuple[str, float, Account] | None = None

    def chosen(self) -> SignIn:
        """What the user chose on the page, or else in the settings."""
        with self._database.connect() as db:
            row = db.execute("SELECT sign_in, reading, assistant FROM model_choice").fetchone()
        if row is None:
            return self._sign_ins.usual()
        found = self._sign_ins.of(row["sign_in"])
        return found._replace(reading=row["reading"], assistant=row["assistant"])

    @property
    def reading_model(self) -> str:
        """The model that reads homes."""
        return self.chosen().reading

    def offers(self) -> list[Offer]:
        """The accounts on this computer. One that does not work is left out."""
        chosen = self.chosen()
        found = [chosen if one.id == chosen.id else one for one in self._sign_ins.all()]
        if chosen.id not in [one.id for one in found]:
            found.insert(0, chosen)
        with ThreadPoolExecutor(max_workers=4) as pool:  # Each program needs a second to answer.
            return [one for one in pool.map(_offer, found) if one]

    def account(self) -> Account:
        """The account that would get the data. It can be a minute old, so it is for the page only.

        Raises HarnessError.
        """
        return self._account_of(self.chosen())

    def _account_of(self, sign_in: SignIn) -> Account:
        with self._lock:
            known = self._account
            if known is None or known[0] != sign_in.id or time.monotonic() - known[1] > _KNOWN_FOR:
                return self._look(sign_in)
            return known[2]

    def _look(self, sign_in: SignIn) -> Account:
        self._account = None
        account = sign_in.harness.account()
        self._account = sign_in.id, time.monotonic(), account
        return account

    def is_on(self) -> bool:
        """Whether the user has allowed the account that the page shows. Raises HarnessError."""
        chosen = self.chosen()
        return self._allows(chosen, self._account_of(chosen))

    def _allows(self, sign_in: SignIn, account: Account) -> bool:
        with self._database.connect() as db:
            row = db.execute("SELECT harness, provider, account FROM model_consent").fetchone()
        return row is not None and tuple(row) == (sign_in.harness.name, *account)

    def switch_on(self, account: Account, choice: Choice | None = None) -> bool:
        """Allow this account, which the user has seen, and use it from now on.

        Without a `choice`, it is the account of the present one. False when the program uses another
        account by now. Raises HarnessError and NoSuchChoice.
        """
        sign_in = self._find(choice) if choice else self.chosen()
        with self._lock:
            if account != self._look(sign_in):
                return False
        usual = self._sign_ins.usual()
        with self._database.connect() as db:
            db.execute("DELETE FROM model_choice")
            if sign_in != usual:  # Else a later change of the settings would do nothing.
                db.execute("INSERT INTO model_choice VALUES (1, ?, ?, ?)", _choice_of(sign_in))
            db.execute(
                "INSERT OR REPLACE INTO model_consent VALUES (1, ?, ?, ?, ?)",
                (sign_in.harness.name, *account, self._clock().isoformat()),
            )
        return True

    def _find(self, choice: Choice) -> SignIn:
        """Only what is on this computer, because the id names a folder where a program runs."""
        present = self.chosen()
        if choice == _choice_of(present):
            return present
        found = next((one for one in self._sign_ins.all() if one.id == choice.sign_in), None)
        if found is None:
            raise NoSuchChoice(sentence(TextKey.ERROR_ACCOUNT_GONE))
        known = {found.reading, found.assistant, *found.harness.models()} - {""}
        if not {choice.reading, choice.assistant} <= known:
            raise NoSuchChoice(sentence(TextKey.ERROR_MODEL_MISSING))
        return found._replace(reading=choice.reading, assistant=choice.assistant)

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
        """Without a `model`, it is the one that the user chose.

        Raises ModelOff, HarnessError, and what `report` raises.
        """
        chosen = self.chosen()
        with self._lock:
            account = self._look(chosen)  # The user can have signed in to another one a moment ago.
        if not self._allows(chosen, account):
            raise ModelOff

        def checked(event: Event) -> None:
            if isinstance(event, Draft) and _is_named(account, event.text):
                raise _names_account()
            report(event)

        model = model or (chosen.assistant if purpose is Purpose.ASSISTANT else chosen.reading)
        started, cost = time.monotonic(), None
        fault: str | None = "stopped"
        try:
            reply = chosen.harness.run(question, model, timeout, checked)
            cost = reply.cost
            if _is_named(account, json.dumps(reply.answer, ensure_ascii=False)):
                raise _names_account()
            fault = None
            return reply
        except HarnessError as error:
            fault = error.fault
            raise
        finally:
            seconds = time.monotonic() - started
            self._store(purpose, chosen.harness.name, model, versions, seconds, cost, fault)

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
        harness: str,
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
                    harness,
                    model,
                    *versions,
                    round(seconds, 2),
                    None if cost is None else str(cost),
                    fault,
                ),
            )


def _choice_of(sign_in: SignIn) -> Choice:
    return Choice(sign_in.id, sign_in.reading, sign_in.assistant)


def _offer(sign_in: SignIn) -> Offer | None:
    try:
        account, models = sign_in.harness.account(), sign_in.harness.models()
    except HarnessError:
        return None
    own = [one for one in (sign_in.reading, sign_in.assistant) if one]
    return Offer(_choice_of(sign_in), sign_in.harness.name, account, tuple(dict.fromkeys([*own, *models])))


def _is_named(account: Account, text: str) -> bool:
    """Whether a text names the account. A short name, or that of the provider, is a word like any other."""
    name = account.name.casefold()
    if name == account.provider.casefold() or ("@" not in name and len(name) < _LEAST_NAME):
        return False
    return re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text.casefold()) is not None


def _names_account() -> HarnessError:
    """Claude Code tells the model the email address of the account."""
    return HarnessError(Fault.BAD_REPLY, "The answer named your account, so Boligradar did not keep it.")
