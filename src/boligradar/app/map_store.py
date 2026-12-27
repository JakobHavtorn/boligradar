"""The map file in the data folder, and its download in the background."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import NamedTuple

import httpx2

from boligradar.basemap.archive import MapArchive
from boligradar.basemap.download import DownloadError, download_map


class Progress(NamedTuple):
    done: int  # bytes
    total: int  # 0 until we know which parts of the world map we need


class _Stopped(Exception):
    """The user stopped the download."""


class MapStore:
    def __init__(self, file: Path, transport: httpx2.BaseTransport | None = None) -> None:
        self._file = file
        self._transport = transport
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._open: tuple[tuple[int, int], MapArchive] | None = None
        self.progress: Progress | None = None  # None when no download runs
        self.problem: str | None = None  # why the last download failed

    def archive(self) -> MapArchive | None:
        """The map on this computer. Another program can replace it, so we look at the file each time."""
        try:
            now = self._file.stat()
            version = (now.st_ino, now.st_mtime_ns)
            if self._open is None or self._open[0] != version:
                self._open = version, MapArchive(self._file)
        except FileNotFoundError:
            return None
        except (OSError, ValueError, LookupError):
            logging.getLogger(__name__).exception("cannot read the map")
            return None
        return self._open[1]

    def start_download(self) -> None:
        """Download the newest map, unless that already happens."""
        with self._lock:
            if self._thread is None:
                self._stop.clear()
                self.progress, self.problem = Progress(0, 0), None
                self._thread = threading.Thread(target=self._download, name="map", daemon=True)
                self._thread.start()

    def stop_download(self) -> None:
        self._stop.set()

    def wait(self, seconds: float) -> None:
        """Wait until the download ends. For tests."""
        if thread := self._thread:
            thread.join(seconds)

    def _download(self) -> None:
        problem = None
        try:
            download_map(self._file, self._report, transport=self._transport)
        except _Stopped:
            pass
        except DownloadError as error:
            problem = str(error)
        except Exception as error:
            # The thread must end in a known state, or the page would show a download that never ends.
            logging.getLogger(__name__).exception("the download of the map stopped")
            problem = f"The download stopped because of a fault: {type(error).__name__}"
        with self._lock:
            self.progress, self.problem, self._thread = None, problem, None

    def _report(self, done: int, total: int) -> None:
        if self._stop.is_set():
            raise _Stopped
        self.progress = Progress(done, total)
