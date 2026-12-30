"""Gets the timetables of all public transport in Denmark from Rejseplanen, as one GTFS file.

Rejseplanen puts the file on its site for anyone, without a key, and makes a new one now and then. We get it
when a person asks for it. A file that did not change since the last one is not downloaded again.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

import httpx2

from boligradar.travel.geofabrik import USER_AGENT, Report
from boligradar.travel.network import GetDaycares, NetworkError, build_network, find_network
from boligradar.travel.timetables import TimetableError, TimetableInfo, read_timetable

SOURCE = "https://www.rejseplanen.info/labs/GTFS.zip"
CREDIT = "Timetables from Rejseplanen"
_TRIES = 3


def download_timetables(
    folder: Path,
    report: Report,
    get_daycares: GetDaycares = lambda: None,
    *,
    transport: httpx2.BaseTransport | None = None,
    sleep: Callable[[float], None] = time.sleep,
    today: Callable[[], date] = date.today,
) -> None:
    """Get the newest timetables, and build the network again from its roads with them.

    `report` is as in `download_network`. Without a network there are no roads, so the roads come first.
    """
    current = find_network(folder)
    if current is None:
        raise NetworkError("Download the roads first. Public transport needs them.")
    current.check_roads()  # before the download, which is then for nothing
    part = folder / "timetables.part"
    try:
        known = current.info.timetables
        changed = _fetch(part, report, known.changed if known else None, transport, sleep)
        if changed is None:
            return  # Rejseplanen has no newer file.
        try:
            info = read_timetable(part, changed, today())
        except TimetableError as error:
            raise NetworkError(str(error)) from error
        size = part.stat().st_size

        def get_timetables(file: Path) -> TimetableInfo:
            os.replace(part, file)
            return info

        build_network(folder, current.keep_roads, lambda: report(size, size), get_daycares, get_timetables)
    finally:
        part.unlink(missing_ok=True)


def _fetch(
    file: Path,
    report: Report,
    since: str | None,
    transport: httpx2.BaseTransport | None,
    sleep: Callable[[float], None],
) -> str | None:
    """Write the newest file. It returns its `Last-Modified`, or None when it did not change `since` then."""
    headers = {"User-Agent": USER_AGENT} | ({"If-Modified-Since": since} if since else {})
    fault = "it gave no answer"
    with httpx2.Client(headers=headers, timeout=60, transport=transport, follow_redirects=True) as http:
        for attempt in range(_TRIES):
            sleep(5.0 * attempt)
            try:
                with http.stream("GET", SOURCE) as reply:
                    if reply.status_code == 304:
                        return None
                    if reply.status_code != 200:
                        fault = f"it answered {reply.status_code}"
                        if reply.status_code < 500:
                            break
                        continue
                    total = int(reply.headers.get("Content-Length", 0))
                    with file.open("wb") as opened:
                        for part in reply.iter_raw(1 << 20):
                            opened.write(part)
                            report(opened.tell(), total)
                        done = opened.tell()
                    if done > 0 and done >= total:
                        return reply.headers.get("Last-Modified", "")
                    fault = "the file was not complete"
            except httpx2.HTTPError as error:
                fault = type(error).__name__
    raise NetworkError(f"Rejseplanen, which has the timetables, did not give the file: {fault}.")
