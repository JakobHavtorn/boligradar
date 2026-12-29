"""Builds the road network that the route planner uses, and the list of places, from a file of
OpenStreetMap."""

from __future__ import annotations

import json
import shutil
import subprocess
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

CREDIT = "© OpenStreetMap contributors"
_BUILDER = Path(valhalla.__file__).parent / "bin" / "valhalla_build_tiles"
_PLACES = "places.sqlite3"
_WAIT = 0.2  # seconds between two looks at the builder

# None when no register is there to ask. It raises `NetworkError` when there is one, but it does not answer.
type GetDaycares = Callable[[], Sequence[Point] | None]


class NetworkError(Exception):
    """The network could not be made. The message is for the user."""


class NetworkInfo(NamedTuple):
    day: date  # of the data
    size: int  # bytes on the disk
    all_daycares: bool = False  # Whether a register added those that the map lacks.


class Network:
    """A network that is complete."""

    def __init__(self, folder: Path) -> None:
        self.tiles = folder / "tiles"
        self.places = folder / _PLACES
        self.answers = folder / "answers.sqlite3"  # what we calculate with it
        stored = json.loads((folder / "info.json").read_text())
        self.info = NetworkInfo(
            date.fromisoformat(stored["day"]), stored["size"], stored.get("all_daycares", False)
        )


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
) -> None:
    """Make a new network. The earlier one stays until the new one is complete.

    `get_roads` writes the file of OpenStreetMap, and it goes away after the build. `still_wanted` is
    called while we build. When it raises, the work stops and leaves nothing behind. `get_daycares` gives
    the buildings of a register, because the map lacks many. It comes first: when it raises, the earlier
    network stays, and no roads are downloaded for nothing.
    """
    buildings = get_daycares()
    unfinished = folder / "unfinished"
    try:
        shutil.rmtree(unfinished, ignore_errors=True)
        (unfinished / "tiles").mkdir(parents=True)
        roads = unfinished / "roads.osm.pbf"
        get_roads(roads)
        day = _day_of(roads)
        _build(roads, unfinished / "tiles", still_wanted)
        places = read_places(roads, still_wanted)
        save_places(unfinished / _PLACES, places if buildings is None else add_daycares(places, buildings))
        roads.unlink()
        size = sum(file.stat().st_size for file in unfinished.rglob("*") if file.is_file())
        info = {"day": day.isoformat(), "size": size, "all_daycares": buildings is not None}
        (unfinished / "info.json").write_text(json.dumps(info))
        # The time in the name keeps two networks of the same day apart.
        unfinished.rename(folder / f"{day.isoformat()}-{time.time_ns()}")
    except OSError as error:
        raise NetworkError(f"The roads could not be stored: {error.strerror}.") from error
    finally:
        shutil.rmtree(unfinished, ignore_errors=True)
    for old in sorted(folder.glob("*/info.json"))[:-1]:
        shutil.rmtree(old.parent, ignore_errors=True)


def _day_of(roads: Path) -> date:
    try:
        with osmium.io.Reader(str(roads)) as reader:
            stamp = reader.header().get("osmosis_replication_timestamp")
        return datetime.fromisoformat(stamp).date() if stamp else date.today()
    except (RuntimeError, ValueError) as error:
        raise NetworkError("The file with the roads has a form that we cannot read.") from error


def _build(roads: Path, tiles: Path, still_wanted: Callable[[], None]) -> None:
    config = roads.with_name("valhalla.json")
    config.write_text(json.dumps(get_config(tile_extract="", tile_dir=tiles)))
    log = roads.with_name("log")
    with log.open("w") as opened:
        builder = subprocess.Popen(
            [_BUILDER, "-c", config, roads], stdout=opened, stderr=subprocess.STDOUT, cwd=roads.parent
        )
        try:
            while builder.poll() is None:
                still_wanted()
                time.sleep(_WAIT)
        finally:
            builder.kill()
            builder.wait()
    if builder.returncode != 0 or not any(tiles.rglob("*.gph")):
        raise NetworkError("The network could not be built from the roads.")
    config.unlink()
    log.unlink()
