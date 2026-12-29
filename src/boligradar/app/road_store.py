"""The road network in the data folder, and its download in the background."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Protocol

import httpx2

from boligradar.app.download import Download
from boligradar.travel.geofabrik import download_network
from boligradar.travel.network import Network, NetworkError, NetworkInfo, find_network
from boligradar.travel.router import Router, ValhallaRouter


class Roads(Protocol):
    download: Download

    def info(self) -> NetworkInfo | None:
        """About the network on this computer. None when there is none."""
        ...

    def router(self) -> Router | None: ...


class RoadStore:
    def __init__(self, folder: Path, transport: httpx2.BaseTransport | None = None) -> None:
        self._folder = folder
        self._lock = threading.Lock()
        self._open: tuple[Network, ValhallaRouter] | None = None
        self.download = Download(
            "roads", lambda report: download_network(folder, report, transport), NetworkError
        )

    def info(self) -> NetworkInfo | None:
        opened = self._newest()
        return opened and opened[0].info

    def router(self) -> Router | None:
        opened = self._newest()
        return opened and opened[1]

    def _newest(self) -> tuple[Network, ValhallaRouter] | None:
        """The newest network. Another program can add one, so we look each time."""
        with self._lock:
            try:
                network = find_network(self._folder)
                if network is None:
                    self._open = None
                elif self._open is None or self._open[0].tiles != network.tiles:
                    self._open = network, ValhallaRouter(network.tiles)
            except (OSError, ValueError, LookupError, RuntimeError):
                logging.getLogger(__name__).exception("cannot read the road network")
                self._open = None
            return self._open
