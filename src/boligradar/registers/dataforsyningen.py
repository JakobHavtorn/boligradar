"""The shared access to Dataforsyningen, which serves the aerial photos (ortofoto) for a token of its own.

The token is not the key of Datafordeler: the two services have separate keys, each with its own
account. Since 30 November 2026 every service of Dataforsyningen needs a login, and an API key
lasts 14 days on a user account and up to 2 years under an organisation
(https://dataforsyningen.dk/help, read on 2 January 2027).

The aerial photos come from the WMTS service `orto_foraar`
(https://confluence.kds.dk/spaces/MYD/pages/158368430/WMTS, read on 2 January 2027). It serves
JPEG tiles in EPSG:25832 on the tile matrix set "View1", with 256-pixel tiles whose origin is
(120000, 6500000) and whose levels are L00 to L15, the same tiling as the noise map. Dataforsyningen
moved to a new platform on 30 November 2026 and its overview lists the orthophoto only as WMS from
the first quarter of 2027, so the endpoint may change: a token that the service does not accept
leaves the map without aerial photos, and no switch for them.

The photos are the spring orthophotos of GeoDanmark, drawn each year before the leaves come. The
data is open with credit, under CC BY 4.0 (dataforsyningen.dk, read on 2 January 2027), so the
tool may keep a copy on this computer.
"""

from __future__ import annotations

import time
from collections.abc import Callable

import httpx2

from boligradar.registers.base import USER_AGENT
from boligradar.registers.datafordeler import KeyState

SITE = "https://api.dataforsyningen.dk"
ORTOFOTO = f"{SITE}/wmts/orto_foraar"
# The check of a token asks an open service of the same platform: the orthophoto service is listed
# for the first quarter of 2027, so it may refuse every token while the token itself is fine.
CHECK_SERVICE = f"{SITE}/wms/natur_friluftskort"
_LAYER = "orto_foraar"
_TILE_MATRIX_SET = "View1"
# The service does not tell when a token expires, so we have to try it.
_TRY_AGAIN_AFTER = 3600.0


class Dataforsyningen:
    """Asks the WMTS service of the aerial photos, with the token of its own account."""

    def __init__(
        self,
        read_token: Callable[[], str | None],
        transport: httpx2.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """`read_token` runs before each request, so a new token works without a restart."""
        self._read_token = read_token
        self._transport = transport
        self._sleep = sleep
        self._clock = clock
        # The last token that we used, whether it worked, and when that was.
        self._last_use: tuple[str, KeyState, float] | None = None

    def key_state(self, *, try_now: bool = False) -> KeyState:
        """Whether the token works. It asks the service at most once an hour, unless `try_now`."""
        token = self._read_token()
        if not token:
            return KeyState.MISSING
        last = self._last_use
        is_recent = last is not None and last[0] == token and self._clock() - last[2] < _TRY_AGAIN_AFTER
        if try_now or not is_recent:
            self.capabilities()
        return self._last_use[1] if self._last_use else KeyState.UNKNOWN

    def try_key(self, token: str) -> KeyState:
        """Whether another token works, without using it for anything else."""
        other = Dataforsyningen(lambda: token, self._transport, self._sleep, self._clock)
        return other.key_state(try_now=True)

    def capabilities(self) -> httpx2.Response | None:
        """Asks the smallest question of an open service of the same platform. It says whether the
        token works, also while the aerial service itself is closed."""
        return self._ask(
            {"service": "WMS", "version": "1.3.0", "request": "GetCapabilities"}, url=CHECK_SERVICE
        )

    def tile(self, level: int, row: int, column: int) -> httpx2.Response | None:
        """One aerial photo, or None when the service does not answer."""
        return self._ask(
            {
                "service": "WMTS",
                "version": "1.0.0",
                "request": "GetTile",
                "layer": _LAYER,
                "style": "default",
                "format": "image/jpeg",
                "tilematrixset": _TILE_MATRIX_SET,
                "tilematrix": f"L{level:02}",
                "tilerow": str(row),
                "tilecol": str(column),
            }
        )

    def _ask(self, question: dict[str, str], url: str = ORTOFOTO) -> httpx2.Response | None:
        """One question with the token, which goes in a header and never in a link that we write down."""
        token = self._read_token()
        if not token:
            return None
        reply: httpx2.Response | None = None
        with httpx2.Client(
            headers={"User-Agent": USER_AGENT, "token": token}, timeout=40, transport=self._transport
        ) as http:
            try:
                reply = http.get(url, params=question)
            except httpx2.HTTPError:
                reply = None
        self._last_use = token, self._state(reply), self._clock()
        return reply if reply is not None and reply.status_code == 200 else None

    @staticmethod
    def _state(reply: httpx2.Response | None) -> KeyState:
        if reply is None:
            return KeyState.UNKNOWN  # The service did not answer, so the token can still be good.
        return KeyState.WORKS if reply.status_code == 200 else KeyState.REFUSED
