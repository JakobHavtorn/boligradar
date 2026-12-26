"""The `boligradar` command."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import uvicorn

from boligradar.app.api import PAGE_FOLDER, create_api
from boligradar.app.database import Database
from boligradar.app.demo import invented_listings
from boligradar.app.settings import DATA_FOLDER_VARIABLE, DATABASE_FILE, data_folder, load_settings


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="boligradar", description="Finds, ranks and compares homes for sale."
    )
    parser.add_argument(
        "--data", type=Path, help=f"data folder (default: ${DATA_FOLDER_VARIABLE} or the system's)"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="start the tool on this computer")
    serve.add_argument("--port", type=int, default=8765)
    demo = commands.add_parser("demo", help="fill the database with invented homes, for development")
    demo.add_argument("--count", type=int, default=60)
    return parser


def main(arguments: list[str] | None = None) -> int:
    options = _parser().parse_args(arguments)
    folder = data_folder(options.data)
    load_settings(folder)
    database = Database(folder / DATABASE_FILE)
    match options.command:
        case "serve":
            if not PAGE_FOLDER.exists():
                print(
                    "The web page is not built. Run: npm --prefix web ci && npm --prefix web run build",
                    file=sys.stderr,
                )
                return 1
            print(f"Boligradar runs on http://localhost:{options.port}, with data in {folder}")
            uvicorn.run(create_api(database), host="127.0.0.1", port=options.port, log_level="warning")
        case "demo":
            database.save_listings(invented_listings(options.count))
            print(f"Added {options.count} invented homes to {folder}")
    return 0
