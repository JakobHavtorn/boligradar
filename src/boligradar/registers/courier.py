"""Sends the questions to one open service. It tries again when the service has a moment of trouble."""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping

import httpx2

from boligradar.registers.base import USER_AGENT, Unavailable

_TRIES = 3


class Courier:
    """Sends one question at a time, so a service never gets two requests at once."""

    def __init__(
        self,
        name: str,
        url: str,
        transport: httpx2.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.name = name
        self._url = url
        self._transport = transport
        self._sleep = sleep

    def ask(self, question: Mapping[str, str]) -> httpx2.Response | Unavailable:
        """An answer with status 200, or why there is none."""
        problem = Unavailable(f"{self.name} did not answer.")
        with httpx2.Client(headers={"User-Agent": USER_AGENT}, timeout=40, transport=self._transport) as http:
            for attempt in range(_TRIES):
                if attempt:
                    self._sleep(2.0**attempt)
                try:
                    reply = http.get(self._url, params=question)
                except httpx2.HTTPError as error:
                    problem = Unavailable(f"{self.name} did not answer ({type(error).__name__}).")
                    continue
                if reply.status_code == 200:
                    return reply
                problem = Unavailable(f"{self.name} answered {reply.status_code}.")
                if reply.status_code < 500:
                    return problem
        return problem

    @property
    def unreadable(self) -> Unavailable:
        return Unavailable(f"{self.name} gave an answer that we cannot read.")
