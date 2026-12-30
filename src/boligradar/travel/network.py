"""Builds the road network that the route planner uses, and the list of places, from a file of
OpenStreetMap."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
from collections.abc import Callable, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import NamedTuple

import osmium
import valhalla
from valhalla.config import get_config

from boligradar.model import Point
from boligradar.travel.places import add_daycares, read_places, save_places
from boligradar.travel.timetables import TimetableInfo

CREDIT = "© OpenStreetMap contributors"
_TOOLS = Path(valhalla.__file__).parent / "bin"
_PLACES = "places.sqlite3"
_ROADS = "roads.osm.pbf"
_TIMETABLES = "GTFS.zip"
_WAIT = 0.2  # seconds between two looks at the builder
_BUILDING = threading.Lock()  # The roads and the timetables have a download each. Both build here.

# None when no register is there to ask. It raises `NetworkError` when there is one, but it does not answer.
type GetDaycares = Callable[[], Sequence[Point] | None]
# Writes the file of the timetables, and tells what it covers. None when there are no timetables.
type GetTimetables = Callable[[Path], TimetableInfo | None]


class NetworkError(Exception):
    """The network could not be made. The message is for the user."""


class NetworkInfo(NamedTuple):
    day: date  # of the data
    size: int  # bytes on the disk
    all_daycares: bool = False  # Whether a register added those that the map lacks.
    timetables: TimetableInfo | None = None  # None when the network has no public transport


class Network:
    """A network that is complete."""

    def __init__(self, folder: Path) -> None:
        self.tiles = folder / "tiles"
        self.places = folder / _PLACES
        self.answers = folder / "answers.sqlite3"  # what we calculate with it
        # The files that it was built from, so that new timetables need no new roads. Old networks lack them.
        self.roads = folder / _ROADS
        self.timetables = folder / _TIMETABLES
        stored = json.loads((folder / "info.json").read_text())
        timetables = stored.get("timetables")
        self.info = NetworkInfo(
            date.fromisoformat(stored["day"]),
            stored["size"],
            stored.get("all_daycares", False),
            timetables
            and TimetableInfo(
                date.fromisoformat(timetables["first"]),
                date.fromisoformat(timetables["last"]),
                date.fromisoformat(timetables["weekday"]),
                timetables["changed"],
                date.fromisoformat(timetables["downloaded"]),
            ),
        )

    def check_roads(self) -> None:
        """Raises NetworkError when the network lacks the roads to build again from, as older ones do."""
        if not self.roads.exists():
            raise NetworkError("The network has no roads to build again from. Download the roads.")

    def keep_roads(self, file: Path) -> None:
        """Put the roads of this network in `file`, for a new network. Raises NetworkError without them."""
        self.check_roads()
        _share(self.roads, file, "")

    def keep_timetables(self, file: Path) -> TimetableInfo | None:
        """Put the timetables of this network in `file`, for a new network. None when it has none."""
        if self.info.timetables is None:
            return None
        _share(self.timetables, file, "The network has no timetables to build again from.")
        return self.info.timetables


def _share(source: Path, target: Path, problem: str) -> None:
    """A second name for the same bytes, so that two networks need no more room than one."""
    if not source.exists():
        raise NetworkError(problem)
    target.unlink(missing_ok=True)
    try:
        os.link(source, target)
    except OSError:
        shutil.copyfile(source, target)


def find_network(folder: Path) -> Network | None:
    """The newest complete network in the folder."""
    for info in sorted(folder.glob("*/info.json"), reverse=True):
        return Network(info.parent)
    return None


def build_network(
    folder: Path,
    get_roads: Callable[[Path], object],
    still_wanted: Callable[[], None] = lambda: None,
    get_daycares: GetDaycares = lambda: None,
    get_timetables: GetTimetables = lambda _: None,
) -> None:
    """Make a new network. The earlier one stays until the new one is complete.

    `get_roads` writes the file of OpenStreetMap, and `get_timetables` that of the timetables. Both stay
    with the network, so that the other can change without a new download. `still_wanted` is called while
    we build. When it raises, the work stops and leaves nothing behind. `get_daycares` gives the buildings
    of a register, because the map lacks many. It comes first: when it raises, the earlier network stays,
    and no roads are downloaded for nothing.
    """
    with _BUILDING:
        _build_network(folder, get_roads, still_wanted, get_daycares(), get_timetables)
    for old in sorted(folder.glob("*/info.json"))[:-1]:
        shutil.rmtree(old.parent, ignore_errors=True)


def _build_network(
    folder: Path,
    get_roads: Callable[[Path], object],
    still_wanted: Callable[[], None],
    buildings: Sequence[Point] | None,
    get_timetables: GetTimetables,
) -> None:
    unfinished = folder / "unfinished"
    try:
        shutil.rmtree(unfinished, ignore_errors=True)
        (unfinished / "tiles").mkdir(parents=True)
        roads = unfinished / _ROADS
        get_roads(roads)
        day = _day_of(roads)
        timetables = get_timetables(unfinished / _TIMETABLES)
        if timetables:
            _add_transit(unfinished, still_wanted)
        _build(roads, unfinished / "tiles", still_wanted, unfinished if timetables else None)
        shutil.rmtree(unfinished / "transit", ignore_errors=True)
        places = read_places(roads, still_wanted)
        save_places(unfinished / _PLACES, places if buildings is None else add_daycares(places, buildings))
        size = sum(file.stat().st_size for file in unfinished.rglob("*") if file.is_file())
        info = {"day": day.isoformat(), "size": size, "all_daycares": buildings is not None}
        if timetables:
            info["timetables"] = timetables._asdict() | {
                key: getattr(timetables, key).isoformat()
                for key in ("first", "last", "weekday", "downloaded")
            }
        (unfinished / "info.json").write_text(json.dumps(info))
        # The time in the name keeps two networks of the same day apart.
        unfinished.rename(folder / f"{day.isoformat()}-{time.time_ns()}")
    except OSError as error:
        raise NetworkError(f"The roads could not be stored: {error.strerror}.") from error
    finally:
        shutil.rmtree(unfinished, ignore_errors=True)


def _day_of(roads: Path) -> date:
    try:
        with osmium.io.Reader(str(roads)) as reader:
            stamp = reader.header().get("osmosis_replication_timestamp")
        return datetime.fromisoformat(stamp).date() if stamp else date.today()
    except (RuntimeError, ValueError) as error:
        raise NetworkError("The file with the roads has a form that we cannot read.") from error


def _add_transit(folder: Path, still_wanted: Callable[[], None]) -> None:
    """Turn the timetables into the tiles of public transport, which the build joins to the roads."""
    feed = folder / "feeds" / "rejseplanen"
    feed.mkdir(parents=True)
    try:
        shutil.unpack_archive(folder / _TIMETABLES, feed, "zip")
        config = _config(folder, folder / "tiles", folder)
        # On all threads, Denmark needs 8 GB at the peak, and on 2 threads 3.7 GB, in 11 minutes.
        _run([_TOOLS / "valhalla_ingest_transit", "-c", config, "-j", "2"], folder, still_wanted)
        _run([_TOOLS / "valhalla_convert_transit", "-c", config], folder, still_wanted)
    except (NetworkError, OSError, ValueError) as error:
        raise NetworkError("The timetables could not be added to the network.") from error
    finally:
        shutil.rmtree(folder / "feeds", ignore_errors=True)


def _config(folder: Path, tiles: Path, transit: Path | None) -> Path:
    config = get_config(tile_extract="", tile_dir=tiles)
    if transit:
        config["mjolnir"]["transit_feeds_dir"] = str(transit / "feeds")
        config["mjolnir"]["transit_dir"] = str(transit / "transit")
    file = folder / "valhalla.json"
    file.write_text(json.dumps(config))
    return file


def _build(roads: Path, tiles: Path, still_wanted: Callable[[], None], transit: Path | None) -> None:
    """`transit` is the folder with the tiles of public transport, if any."""
    config = _config(roads.parent, tiles, transit)
    _run([_TOOLS / "valhalla_build_tiles", "-c", config, roads], roads.parent, still_wanted)
    if not any(tiles.rglob("*.gph")):
        raise NetworkError("The network could not be built from the roads.")
    config.unlink()


def _run(command: Sequence[str | Path], folder: Path, still_wanted: Callable[[], None]) -> None:
    """Run a tool of Valhalla, and stop it when the user does."""
    log = folder / "log"
    with log.open("w") as opened:
        tool = subprocess.Popen(command, stdout=opened, stderr=subprocess.STDOUT, cwd=folder)
        try:
            while tool.poll() is None:
                still_wanted()
                time.sleep(_WAIT)
        finally:
            tool.kill()
            tool.wait()
    if tool.returncode != 0:
        raise NetworkError("The network could not be built from the roads.")
    log.unlink()
