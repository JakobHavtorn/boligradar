"""The shared access to Datafordeler, where the state gives out its basic registers.

Documentation: https://confluence.kds.dk/pages/viewpage.action?pageId=187105434
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable, Iterable, Iterator
from datetime import UTC, datetime
from enum import StrEnum
from itertools import batched
from typing import Any

import httpx2

from boligradar.registers.base import UNEXPECTED_FORM, USER_AGENT, Answer, Found, NotFound, Unavailable

SITE = "https://graphql.datafordeler.dk"
UNREADABLE = Unavailable("Datafordeler gave an answer that we cannot read.")
_HELP = 'You can add one under "Keys", at the top of the page.'
# The part before "_" in the name of an entity says which register has it.
_REGISTERS = {
    "DAR": "DAR/v3",
    "DAGI": "DAGI/v2",
    "BBR": "BBR/v3",
    "MAT": "MAT/v3",
    "VUR": "VUR/v2",
    "GEODKV": "GEODKV/v2",
}
# These have a history, so a question must say for which moment it asks.
_WITH_HISTORY = {"DAR", "DAGI", "BBR", "MAT", "GEODKV"}
_MOST_VALUES = 100  # The service refuses a longer list.
_PER_PAGE = 1000
_TRIES = 3
_BUSY = {429, 502, 503, 504}

# The service takes the key only as a part of the link, and these write every link that they open.
for _name in ("httpx2", "httpcore2"):
    logging.getLogger(_name).setLevel(logging.WARNING)


class KeyState(StrEnum):
    WORKS = "works"
    MISSING = "missing"
    REFUSED = "refused"  # The service does not say why. The key can be too old or too new.
    UNKNOWN = "unknown"  # the service did not answer, so the key can still be good


# The service does not tell when a key expires, so we have to try it.
_TRY_AGAIN_AFTER = 3600.0


class NoAnswer(Exception):
    """The service did not answer a question. The text is a sentence for the user, without the key."""


class Datafordeler:
    def __init__(
        self,
        read_key: Callable[[], str | None],
        transport: httpx2.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """`read_key` runs before each request, so a new key works without a restart."""
        self._read_key = read_key
        self._transport = transport
        self._sleep = sleep
        self._clock = clock
        # The last key that we used, whether it worked, and when that was.
        self._last_use: tuple[str, KeyState, float] | None = None

    @property
    def has_key(self) -> bool:
        """It asks nobody, so the key can still be one that the service refuses."""
        return bool(self._read_key())

    def key_state(self, *, try_now: bool = False) -> KeyState:
        """Whether the key works. It asks the service at most once an hour, unless `try_now` is set."""
        key = self._read_key()
        if not key:
            return KeyState.MISSING
        last = self._last_use
        is_recent = last is not None and last[0] == key and self._clock() - last[2] < _TRY_AGAIN_AFTER
        if try_now or not is_recent:
            self.answer(lambda: self.find("DAR_Postnummer", "postnr", postnr=["8000"]))
        return self._last_use[1] if self._last_use else KeyState.UNKNOWN

    def try_key(self, key: str) -> KeyState:
        """Whether another key works, without using it for anything else."""
        other = Datafordeler(lambda: key, self._transport, self._sleep, self._clock)
        return other.key_state(try_now=True)

    @property
    def key_problem(self) -> str | None:
        """Why no question can be asked."""
        return {
            KeyState.MISSING: f"This needs a key for the public registers. {_HELP}",
            KeyState.REFUSED: "Datafordeler does not accept the key. It may have expired.",
        }.get(self.key_state())

    def answer[T](self, read: Callable[[], T | None]) -> Answer[T]:
        """Run code that asks one or more questions, and turn every fault into an answer."""
        try:
            value = read()
        except NoAnswer as fault:
            return Unavailable(str(fault))
        except UNEXPECTED_FORM:
            return UNREADABLE
        return NotFound() if value is None else Found(value)

    def find(self, entity: str, fields: str, **among: Iterable[str | int]) -> list[dict[str, Any]]:
        """The objects that have, in the named column, one of the given values.

        `fields` names the columns to give. Raises `NoAnswer`.
        """
        [(column, values)] = among.items()
        found: list[dict[str, Any]] = []
        for batch in batched(dict.fromkeys(values), _MOST_VALUES):
            found += self._pages(entity, fields, f"{column}: {{in: {json.dumps(batch)}}}")
        return found

    def touching(self, entity: str, fields: str, shape: str) -> list[dict[str, Any]]:
        """The objects that share a point with a shape, in WKT and metres. Raises `NoAnswer`."""
        where = f"geometri: {{intersects: {{wkt: {json.dumps(shape)}, crs: 25832}}}}"
        return list(self._pages(entity, fields, where))

    def _pages(self, entity: str, fields: str, where: str) -> Iterator[dict[str, Any]]:
        register = entity.partition("_")[0]
        moment = ""
        if register in _WITH_HISTORY:
            now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            moment = f'virkningstid: "{now}", registreringstid: "{now}", '
        after = ""
        while True:
            question = (
                f"{{{entity}(first: {_PER_PAGE}, {after}{moment}where: {{{where}}}) "
                f"{{nodes {{{fields}}} pageInfo {{hasNextPage endCursor}}}}}}"
            )
            answer = self._ask(_REGISTERS[register], question)[entity]
            yield from answer["nodes"]
            if not answer["pageInfo"]["hasNextPage"]:
                return
            after = f"after: {json.dumps(answer['pageInfo']['endCursor'])}, "

    def _ask(self, path: str, question: str) -> dict[str, Any]:
        key = self._read_key()
        if not key:
            raise NoAnswer(f"The public registers are not asked, because there is no key. {_HELP}")
        reply = self._send(key, path, question)
        self._last_use = key, _KEY_STATES.get(reply.status_code, KeyState.UNKNOWN), self._clock()
        if reply.status_code == 401:
            raise NoAnswer(
                "Datafordeler refused the key. It may have expired, or it may be new: a new key works after "
                f"about 15 minutes. {_HELP}"
            )
        if reply.status_code != 200:
            raise NoAnswer(f"Datafordeler answered {reply.status_code}.")
        content = reply.json()
        if content.get("errors"):
            # A part of the answer can be there too, but it is not the whole answer.
            raise NoAnswer("Datafordeler could not answer a question.")
        return dict(content["data"])

    def _send(self, key: str, path: str, question: str) -> httpx2.Response:
        headers = {"User-Agent": USER_AGENT}
        with httpx2.Client(headers=headers, timeout=40, transport=self._transport) as http:
            for attempt in range(1, _TRIES + 1):
                try:
                    reply = http.post(f"{SITE}/{path}", params={"apiKey": key}, json={"query": question})
                except httpx2.HTTPError as error:
                    self._last_use = key, KeyState.UNKNOWN, self._clock()
                    # Only the kind of error, and no cause, because their texts have the link with the key.
                    raise NoAnswer(f"Datafordeler did not answer ({type(error).__name__}).") from None
                if reply.status_code not in _BUSY or attempt == _TRIES:
                    break
                self._sleep(2.0**attempt)
        return reply


_KEY_STATES = {200: KeyState.WORKS, 401: KeyState.REFUSED}
