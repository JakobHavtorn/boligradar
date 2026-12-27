"""The shared access to Bifrost on Dataforsyningen, which answers from several official registers.

Documentation: https://docs.dataforsyningen.dk/bifrost
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import httpx2
from pyproj import Transformer

from boligradar.registers.base import Unavailable

SITE = "https://bifrost.dataforsyningen.dk"
USER_AGENT = "boligradar (+https://github.com/JakobHavtorn/boligradar)"
UNREADABLE = Unavailable("The address service gave an answer that we cannot read.")
# What Python raises when a value has another form than we expect.
UNEXPECTED_FORM = (AttributeError, LookupError, TypeError, ValueError)
_TRIES = 3
_LONGEST_PAUSE = 10.0
_HELP = 'README.md explains how to get one, under "Addresses".'
# The registers give EPSG:25832, in metres. The map needs longitude and latitude.
_TO_WGS84 = Transformer.from_crs(25832, 4326, always_xy=True)
_FROM_WGS84 = Transformer.from_crs(4326, 25832, always_xy=True)


def to_degrees(easting: float, northing: float, digits: int = 6) -> tuple[float, float]:
    """The longitude and latitude in WGS84. Six digits are about 10 cm."""
    longitude, latitude = _TO_WGS84.transform(easting, northing, errcheck=True)
    return round(longitude, digits), round(latitude, digits)


def to_metres(longitude: float, latitude: float) -> tuple[float, float]:
    """The easting and northing in the system of the registers."""
    easting, northing = _FROM_WGS84.transform(longitude, latitude, errcheck=True)
    return round(easting, 1), round(northing, 1)


class Bifrost:
    def __init__(
        self,
        read_key: Callable[[], str | None],
        transport: httpx2.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """`read_key` runs before each request, so a new key works without a restart."""
        self._read_key = read_key
        self._transport = transport
        self._sleep = sleep

    @property
    def key_problem(self) -> str | None:
        """Why no question can be asked. A key that has expired shows only when we use it."""
        return None if self._read_key() else f"This needs a key for the address service. {_HELP}"

    def ask(self, path: str, question: object) -> Any | Unavailable:
        """Send a question, and return the answer as plain values."""
        key = self._read_key()
        if not key:
            return Unavailable(f"Addresses and borders are not looked up, because there is no key. {_HELP}")
        headers = {"Authorization": f"Bearer {key}", "User-Agent": USER_AGENT}
        with httpx2.Client(headers=headers, timeout=40, transport=self._transport) as http:
            for left in reversed(range(_TRIES)):
                try:
                    reply = http.post(f"{SITE}{path}", json=question)
                except httpx2.HTTPError as error:
                    # Only the kind of error, because its text could repeat what we sent.
                    return Unavailable(f"The address service did not answer ({type(error).__name__}).")
                if reply.status_code != 503 or left == 0:
                    break
                self._sleep(_pause(reply))
        if reply.status_code == 401:
            return Unavailable(
                "The address service refused the key. It may have expired: a key on a personal account lasts "
                f"14 days, and you can renew it. {_HELP}"
            )
        if reply.status_code != 200:
            return Unavailable(f"The address service answered {reply.status_code}.")
        try:
            return reply.json()
        except ValueError:
            return UNREADABLE


def _pause(reply: httpx2.Response) -> float:
    asked = reply.headers.get("Retry-After", "")
    return min(float(asked), _LONGEST_PAUSE) if asked.isdecimal() else 1.0
