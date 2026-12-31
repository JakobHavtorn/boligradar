"""Gets the roads of Denmark from Geofabrik, which cuts them out of OpenStreetMap each day.

It allows programs that download with care:
https://blog.geofabrik.de/index.php/2025/09/10/download-responsibly/
So we get one file when a person asks for it, and never the same bytes twice.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

import httpx2

from boligradar.travel.network import GetDaycares, NetworkError, build_network, find_network

SOURCE = "https://download.geofabrik.de/europe/denmark-latest.osm.pbf"
USER_AGENT = "boligradar (+https://github.com/JakobHavtorn/boligradar)"
_TRIES = 3

type Report = Callable[[int, int], None]


def download_network(
    folder: Path,
    report: Report,
    get_daycares: GetDaycares = lambda: None,
    *,
    transport: httpx2.BaseTransport | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Get the newest roads, and build the network from them, with the timetables of the current one.

    `report` gets the bytes that we have, and all bytes. The two are equal while we build. When it raises,
    the work stops.
    """
    current = find_network(folder)
    size = 0

    def get_roads(file: Path) -> None:
        nonlocal size
        _fetch(file, report, transport, sleep)
        size = file.stat().st_size

    build_network(
        folder,
        get_roads,
        lambda: report(size, size),
        get_daycares,
        current.keep_timetables if current else lambda _: None,
    )


def _fetch(
    file: Path, report: Report, transport: httpx2.BaseTransport | None, sleep: Callable[[float], None]
) -> None:
    address = SOURCE
    headers = {"User-Agent": USER_AGENT}
    fault = "it gave no answer"
    with (
        file.open("wb") as opened,
        httpx2.Client(headers=headers, timeout=60, transport=transport, follow_redirects=True) as http,
    ):
        for attempt in range(_TRIES):
            sleep(5.0 * attempt)
            have = opened.tell()
            try:
                with http.stream(
                    "GET", address, headers={"Range": f"bytes={have}-"} if have else {}
                ) as reply:
                    if reply.status_code not in (200, 206):
                        fault = f"it answered {reply.status_code}"
                        if reply.status_code < 500:
                            break
                        continue
                    address = str(reply.url)  # the file of one day, so that a second try continues with it
                    if have and reply.status_code == 200:  # The server starts again.
                        have = opened.seek(0)
                        opened.truncate()
                    total = have + int(reply.headers.get("Content-Length", 0))
                    for part in reply.iter_raw(1 << 20):
                        opened.write(part)
                        report(opened.tell(), total)
                if opened.tell() >= total > 0:
                    return
                fault = "the file was not complete"
            except httpx2.HTTPError as error:
                fault = type(error).__name__
    raise NetworkError(f"Geofabrik, which has the roads, did not give the file: {fault}.")
