"""The `boligradar` command."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import uvicorn

from boligradar.app.api import PAGE_FOLDER, create_api
from boligradar.app.collect import Progress, collect
from boligradar.app.database import Database
from boligradar.app.demo import DEMO_AREAS, InventedSource
from boligradar.app.settings import DATA_FOLDER_VARIABLE, DATABASE_FILE, data_folder, load_settings
from boligradar.app.source_list import enabled_sources
from boligradar.model import Area, AreaKind
from boligradar.search.municipalities import MUNICIPALITIES
from boligradar.sources.base import ListingSource, SourceError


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
    gather = commands.add_parser("collect", help="collect the homes for sale in some areas")
    gather.add_argument("--postcode", type=_postcode, action="append", default=[], dest="areas")
    gather.add_argument(
        "--municipality", type=_municipality, action="append", dest="areas", help="name or official code"
    )
    demo = commands.add_parser("demo", help="fill the database with invented homes, for development")
    demo.add_argument("--count", type=int, default=60)
    return parser


def _postcode(text: str) -> Area:
    if not (len(text) == 4 and text.isdecimal()):
        raise argparse.ArgumentTypeError(f"{text} is not a postcode of four digits")
    return Area(kind=AreaKind.POSTCODE, code=text)


def _municipality(text: str) -> Area:
    for code, name in MUNICIPALITIES.items():
        if text.casefold() in (code, name.casefold()):
            return Area(kind=AreaKind.MUNICIPALITY, code=code)
    raise argparse.ArgumentTypeError(f"{text} is not a municipality")


def _collect(sources: list[ListingSource], areas: list[Area], database: Database) -> int:
    """Collect each area from each source. Returns 1 when a source failed."""
    failed = False
    for source in sources:
        for area in areas:
            try:
                outcome = collect(source, area, database, _show)
                print(f"\r{source.name}, {area}: {outcome.found} homes, {outcome.gone} gone.           ")
                if outcome.warning:
                    print(outcome.warning, file=sys.stderr)
            except SourceError as error:
                failed = True
                print(f"\n{source.name} gave no usable answer: {error}", file=sys.stderr)
                break
    return int(failed)


def _show(progress: Progress) -> None:
    if not sys.stdout.isatty():
        return
    pages = f", read {progress.pages_read} of {progress.pages} pages" if progress.pages is not None else ""
    print(f"\r{progress.found} homes{pages}   ", end="", flush=True)


def main(arguments: list[str] | None = None) -> int:
    parser = _parser()
    options = parser.parse_args(arguments)
    folder = data_folder(options.data)
    settings = load_settings(folder)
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
            uvicorn.run(
                create_api(database, settings), host="127.0.0.1", port=options.port, log_level="warning"
            )
        case "demo":
            return _collect([InventedSource(options.count)], DEMO_AREAS, database)
        case "collect":
            if not options.areas:
                parser.error("name at least one --postcode or --municipality")
            return _collect(enabled_sources(settings), options.areas, database)
    return 0
