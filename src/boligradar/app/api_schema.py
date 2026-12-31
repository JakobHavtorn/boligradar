"""Prints the schema of the API, from which `npm run types` makes the types of the page."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from boligradar.app.backup_keeper import BackupKeeper
from boligradar.app.collecting.collector import Collector
from boligradar.app.collecting.source_list import Sources
from boligradar.app.demo.demo import InventedKey, InventedPostcodes, InventedRegister, InventedRoads
from boligradar.app.demo.demo_model import InventedSignIns
from boligradar.app.keys import DATAFORDELER
from boligradar.app.storage.database import Database
from boligradar.app.storage.map_store import MapStore
from boligradar.app.storage.settings import DATABASE_FILE, MAP_FILE, Settings
from boligradar.app.web.api import Services, create_api

type Json = dict[str, Any]


def schema() -> Json:
    """What the server sends to the page, and what the page sends back, by the name of the type."""
    types: Json = _openapi()["components"]["schemas"]
    # A type that differs for the two directions has two entries. The page sends what it got, so that one
    # is enough.
    sent = {name.removesuffix("-Output"): one for name, one in types.items() if not name.endswith("-Input")}
    text = json.dumps(sent, ensure_ascii=False).replace('-Output"', '"').replace('-Input"', '"')
    return {
        "openapi": "3.1.0",
        "info": {"title": "Boligradar", "version": "1"},
        "paths": {},
        "components": {"schemas": {name: _tidy(one) for name, one in json.loads(text).items()}},
    }


def _tidy(one: Json) -> Json:
    """The server always sends every property, also one with a default. So none of them is optional."""
    if "properties" not in one:
        return one
    properties = {
        name: {key: value for key, value in about.items() if key not in ("title", "default")}
        for name, about in one["properties"].items()
    }
    return one | {"properties": properties, "required": list(properties)}


def _openapi() -> Json:
    """It needs an API with all its routes, but no data. So all that it asks is invented."""
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        database = Database(folder / DATABASE_FILE)
        api = create_api(
            database,
            Settings(),
            Collector(database, Sources({})),
            MapStore(folder / MAP_FILE),
            InventedRoads(),
            Services(InventedRegister(), InventedPostcodes(), {DATAFORDELER: InventedKey()}),
            InventedSignIns(),
            page_folder=folder / "no-page",
            is_demo=True,
            backups=BackupKeeper(folder / DATABASE_FILE),
        )
        return api.openapi()


if __name__ == "__main__":
    print(json.dumps(schema(), ensure_ascii=False))
