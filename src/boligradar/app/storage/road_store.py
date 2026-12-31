"""The road network in the data folder, and its download in the background."""

from __future__ import annotations

import logging
import sqlite3
import threading
from pathlib import Path
from typing import NamedTuple, Protocol

import httpx2

from boligradar.app.download import Download
from boligradar.model import Point
from boligradar.registers.base import Found, Unavailable
from boligradar.registers.datafordeler import Datafordeler
from boligradar.registers.daycares import daycare_buildings
from boligradar.travel.answers import Answers
from boligradar.travel.geofabrik import download_network
from boligradar.travel.network import GetDaycares, NetworkError, NetworkInfo, find_network
from boligradar.travel.places import Places, load_places
from boligradar.travel.rejseplanen import download_timetables
from boligradar.travel.router import Router, ValhallaRouter


def daycares_of(service: Datafordeler) -> GetDaycares:
    """What a new network needs to know about daycares."""

    def get() -> list[Point] | None:
        if not service.has_key:
            return None
        answer = daycare_buildings(service)
        if isinstance(answer, Unavailable):
            raise NetworkError(
                f"The roads were not downloaded, because we do not get the daycares. {answer.reason}"
            )
        return answer.value if isinstance(answer, Found) else None

    return get


class OpenNetwork(NamedTuple):
    """A network in use, with the places in it and what we have calculated with it."""

    info: NetworkInfo
    router: Router
    places: Places
    answers: Answers


class Roads(Protocol):
    download: Download
    timetables: Download  # They build the network again, from its roads.

    def network(self) -> OpenNetwork | None:
        """The newest network on this computer. None when there is none."""
        ...


class RoadStore:
    def __init__(
        self,
        folder: Path,
        get_daycares: GetDaycares = lambda: None,
        *,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        self._folder = folder
        self._lock = threading.Lock()
        self._opened: tuple[Path, OpenNetwork] | None = None
        self.download = Download(
            "roads",
            lambda report: download_network(folder, report, get_daycares, transport=transport),
            NetworkError,
        )
        self.timetables = Download(
            "timetables",
            lambda report: download_timetables(folder, report, get_daycares, transport=transport),
            NetworkError,
        )

    def network(self) -> OpenNetwork | None:
        # Another program can add a network, so we look each time.
        with self._lock:
            try:
                found = find_network(self._folder)
                if found is None:
                    self._opened = None
                elif self._opened is None or self._opened[0] != found.tiles:
                    self._opened = (
                        found.tiles,
                        OpenNetwork(
                            found.info,
                            ValhallaRouter(
                                found.tiles, found.info.timetables and found.info.timetables.weekday
                            ),
                            load_places(found.places),
                            Answers(found.answers),
                        ),
                    )
            except (OSError, ValueError, LookupError, RuntimeError, sqlite3.Error):
                logging.getLogger(__name__).exception("cannot read the road network")
                self._opened = None
            return self._opened and self._opened[1]
