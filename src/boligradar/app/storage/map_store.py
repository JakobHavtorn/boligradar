"""The map file in the data folder, and its download in the background."""

from __future__ import annotations

import logging
from pathlib import Path

import httpx2

from boligradar.app.download import Download
from boligradar.basemap.archive import MapArchive
from boligradar.basemap.download import DownloadError, download_map


class MapStore:
    def __init__(self, file: Path, transport: httpx2.BaseTransport | None = None) -> None:
        self._file = file
        self._open: tuple[tuple[int, int], MapArchive] | None = None
        self.download = Download(
            "map", lambda report: download_map(file, report, transport=transport), DownloadError
        )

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
