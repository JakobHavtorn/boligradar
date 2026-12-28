"""Gets the documents of local plans from the archive of Plandata.dk, slowly.

The archive refuses all programs in robots.txt. SPEC.md has the reason for the exception, under "Rules for
collecting". It is off until the user switches it on.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable

import httpx2

from boligradar.sources.polite import PoliteClient

NAME = "dokument.plandata.dk"  # of its switch in the settings
SITE = f"https://{NAME}"
LEAST_PAUSE = 10.0  # seconds
_MOST_EXTRA = 3.0
LARGEST = 60_000_000  # bytes. The user can add a file of this size too.
_MOST_REDIRECTS = 3


def pause() -> float:
    """At least 10 seconds, with a random extra, so that the requests have no fixed beat."""
    return LEAST_PAUSE + random.uniform(0, _MOST_EXTRA)


def is_plan_link(url: str | None) -> bool:
    """Whether the link of a plan leads to this archive. We open no other."""
    return url is not None and url.startswith(f"{SITE}/")


class LocalPlanClient:
    def __init__(
        self, sleep: Callable[[float], None] = time.sleep, transport: httpx2.BaseTransport | None = None
    ) -> None:
        self._client = PoliteClient(SITE, pause, transport, sleep)

    def fetch(self, url: str) -> bytes:
        """Raises SourceBlocked, SourceUnavailable, or one of its kinds for a fault of this file only."""
        if not is_plan_link(url):
            raise ValueError(f"{url} is outside {SITE}")
        return self._client.download(url, largest=LARGEST, redirects=_MOST_REDIRECTS)
