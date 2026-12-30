"""The `boligradar` command."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Iterable
from pathlib import Path

import uvicorn

from boligradar.app.api import PAGE_FOLDER, Services, create_api
from boligradar.app.backup import RUNNING_LOCK, BackupError, held
from boligradar.app.backup_command import list_backups, make_backup, restore
from boligradar.app.backup_keeper import BackupKeeper
from boligradar.app.collector import Activity, Collector, collect_round
from boligradar.app.combine import combine_homes
from boligradar.app.database import AlreadyCollecting, Database, DatabaseTooNew
from boligradar.app.demo import (
    DEMO_AREAS,
    InventedAgent,
    InventedBorders,
    InventedKey,
    InventedPhotos,
    InventedPlans,
    InventedPostcodes,
    InventedRegister,
    InventedRoads,
    InventedSource,
    invented_site_checks,
)
from boligradar.app.demo_map import invented_map_provider
from boligradar.app.demo_model import InventedSignIns
from boligradar.app.exchange_store import About
from boligradar.app.home_desk import HomeDesk
from boligradar.app.home_store import now
from boligradar.app.keys import DATAFORDELER, DEMO_KEYS
from boligradar.app.label_store import LabelStore
from boligradar.app.look_up import Registers, look_up_all, site_checks
from boligradar.app.map_store import MapStore
from boligradar.app.measure_command import measure_models
from boligradar.app.measure_desk import MeasureDesk
from boligradar.app.model_desk import ModelDesk
from boligradar.app.orders_command import show_orders
from boligradar.app.question_topics import tools_about
from boligradar.app.road_store import RoadStore, daycares_of
from boligradar.app.settings import (
    DATA_FOLDER_VARIABLE,
    DATABASE_FILE,
    MAP_FILE,
    ROADS_FOLDER,
    Settings,
    data_folder,
    load_settings,
    read_register_key,
)
from boligradar.app.sign_ins import LocalSignIns
from boligradar.app.site_store import look_up_sites
from boligradar.app.source_list import Sources, enabled_sources
from boligradar.app.tool_server import serve_tools
from boligradar.basemap.download import DownloadError, download_map
from boligradar.model import DEFAULT_HOME_TYPES, Area, AreaKind, HomeType
from boligradar.registers.addresses import AddressRegister
from boligradar.registers.borders import BorderRegister
from boligradar.registers.datafordeler import Datafordeler
from boligradar.registers.postcodes import PostcodeRegister
from boligradar.search.municipalities import MUNICIPALITIES
from boligradar.sources.base import SourceError
from boligradar.sources.polite import PoliteClient
from boligradar.travel.geofabrik import download_network
from boligradar.travel.network import NetworkError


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
    serve.add_argument(
        "--demo", action="store_true", help="collect invented homes, and send no request to a real source"
    )
    gather = commands.add_parser("collect", help="collect the homes for sale in some areas")
    gather.add_argument("--postcode", type=_postcode, action="append", default=[], dest="areas")
    gather.add_argument(
        "--municipality", type=_municipality, action="append", dest="areas", help="name or official code"
    )
    gather.add_argument(
        "--type",
        type=HomeType,
        action="append",
        choices=list(HomeType),
        dest="home_types",
        help="default: house and terraced_house",
    )
    background = commands.add_parser("map", help="the background map on this computer")
    background.add_argument("action", choices=["download"], help="get the newest map of Denmark")
    network = commands.add_parser("roads", help="the roads on this computer, to calculate travel times")
    network.add_argument("action", choices=["download"], help="get the newest roads of Denmark")
    measure = commands.add_parser(
        "measure", help="ask a model about the homes that you have labelled, and count what is right"
    )
    measure.add_argument(
        "--model", action="append", default=[], dest="models", help="default: the one in the settings"
    )
    orders = commands.add_parser(
        "orders", help="send invented texts with orders to a model, and see which ones have an effect"
    )
    orders.add_argument(
        "--model", action="append", default=[], dest="models", help="default: the one in the settings"
    )
    # Only the program of the model starts this one, so it is not in the help.
    tools = commands.add_parser("tools")
    tools.add_argument("--home", type=int)  # all homes of the search without it
    tools.add_argument("--search", type=int)  # all searches without it
    tools.add_argument("--private", action="store_true")
    tools.add_argument("--demo", action="store_true")
    commands.add_parser("backup", help="make a backup of your data now")
    back = commands.add_parser("restore", help="go back to a backup")
    back.add_argument("number", type=int, nargs="?", help="of the backup in the list. Without it, you choose")
    back.add_argument(
        "--from", type=Path, dest="place", help="another folder with backups, such as the second"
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


def _collect(
    sources: Sources,
    areas: list[Area],
    home_types: Iterable[HomeType],
    database: Database,
    registers: Registers,
) -> int:
    """Collect each area from each source, and look up addresses and borders.

    Returns 1 when a source failed.
    """
    failed = False
    wanted = [(area, frozenset(home_types)) for area in areas]
    try:
        for source, area, result in collect_round(sources, wanted, database, _show, stopped={}):
            if isinstance(result, SourceError):
                failed = True
                print(f"\n{source} gave no usable answer: {result}", file=sys.stderr)
                continue
            print(f"\r{source}, {area}: {result.found} homes, {result.gone} gone.           ")
            if result.warning:
                print(result.warning, file=sys.stderr)
    except AlreadyCollecting as error:
        print(error, file=sys.stderr)
        return 1
    if problem := look_up_all(registers, database, now):
        print(problem, file=sys.stderr)
    combine_homes(database, now)
    if problem := look_up_sites(registers.sites, database, now):
        print(problem, file=sys.stderr)
    return int(failed)


def _show(activity: Activity) -> None:
    if not sys.stdout.isatty():
        return
    found, pages_read, pages = activity.progress
    read = f", read {pages_read} of {pages} pages" if pages is not None else ""
    print(f"\r{found} homes{read}   ", end="", flush=True)


def _download_map(file: Path) -> int:
    try:
        download_map(file, _show_download)
    except DownloadError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"\nThe map of Denmark is in {file}")
    return 0


def _download_roads(folder: Path, service: Datafordeler) -> int:
    try:
        download_network(folder, _show_download, daycares_of(service))
    except NetworkError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"\nThe roads of Denmark are in {folder}")
    return 0


def _show_download(done: int, total: int) -> None:
    if sys.stdout.isatty():
        print(f"\r{done / 1e6:.0f} of {total / 1e6:.0f} MB   ", end="", flush=True)


def _serve_tools(options: argparse.Namespace, folder: Path, settings: Settings) -> int:
    """Give a model what the page of one home shows. The database is open for reading only."""
    database = Database(folder / DATABASE_FILE, read_only=True)
    roads = InventedRoads() if options.demo else RoadStore(folder / ROADS_FOLDER)
    desk = HomeDesk.of(database, settings, roads, InventedPhotos if options.demo else PoliteClient)
    about = About(options.search, options.home)
    serve_tools(tools_about(desk, about, is_private_open=options.private))
    return 0


def _measure(models: list[str], database: Database, settings: Settings) -> int:
    """Ask each model about each label that it has not seen, and print the counts."""
    model = ModelDesk(database, LocalSignIns(settings.model))
    desk = HomeDesk.of(database, settings, RoadStore(database.folder / ROADS_FOLDER))
    measuring = MeasureDesk(LabelStore(database), desk.homes, desk.questions, desk.photos, model)
    return measure_models(measuring, models or [model.reading_model], desk.questions.facts())


def _invented(count: int) -> Sources:
    return Sources(
        {
            InventedSource.name: lambda: InventedSource(count),
            InventedAgent.name: lambda: InventedAgent(count),
        }
    )


def main(arguments: list[str] | None = None) -> int:
    parser = _parser()
    options = parser.parse_args(arguments)
    try:
        return _run(parser, options)
    except (BackupError, DatabaseTooNew) as error:
        print(error, file=sys.stderr)
        return 1


def _run(parser: argparse.ArgumentParser, options: argparse.Namespace) -> int:
    folder = data_folder(options.data)
    settings = load_settings(folder)
    # These come before `Database`, because it migrates the file.
    match options.command:
        case "map":
            return _download_map(folder / MAP_FILE)
        case "backup":
            return make_backup(folder / DATABASE_FILE, settings.backup.second)
        case "restore" if options.number is None and not sys.stdin.isatty():
            return list_backups(folder / DATABASE_FILE, options.place)
        case "restore":
            return restore(folder / DATABASE_FILE, options.place, options.number)
        case "tools":
            return _serve_tools(options, folder, settings)
    service = Datafordeler(lambda: read_register_key(folder))
    if options.command == "roads":
        return _download_roads(folder / ROADS_FOLDER, service)
    database = Database(folder / DATABASE_FILE)
    if options.command == "measure":
        return _measure(options.models, database, settings)
    if options.command == "orders":
        model = ModelDesk(database, LocalSignIns(settings.model))
        return max(show_orders(model, name) for name in options.models or [model.reading_model])
    registers = Registers(AddressRegister(service), BorderRegister(service), site_checks(settings, service))
    invented_registers = Registers(InventedRegister(), InventedBorders(), invented_site_checks())
    match options.command:
        case "serve":
            if not PAGE_FOLDER.exists():
                print(
                    "The web page is not built. Run: npm --prefix web ci && npm --prefix web run build",
                    file=sys.stderr,
                )
                return 1
            print(f"Boligradar runs on http://localhost:{options.port}, with data in {folder}")
            collector = Collector(
                database,
                _invented(400) if options.demo else enabled_sources(settings),
                registers=invented_registers if options.demo else registers,
            )
            maps = MapStore(folder / MAP_FILE, invented_map_provider() if options.demo else None)
            backups = BackupKeeper(folder / DATABASE_FILE, None if options.demo else settings.backup.second)
            api = create_api(
                database,
                settings,
                collector,
                maps,
                InventedRoads() if options.demo else RoadStore(folder / ROADS_FOLDER, daycares_of(service)),
                Services(
                    InventedRegister(),
                    InventedPostcodes(),
                    {DATAFORDELER: InventedKey(folder / DEMO_KEYS)},
                    InventedPhotos,
                    InventedPlans,
                )
                if options.demo
                else Services(AddressRegister(service), PostcodeRegister(service), {DATAFORDELER: service}),
                InventedSignIns() if options.demo else LocalSignIns(settings.model),
                is_demo=options.demo,
                backups=backups,
            )
            with held(
                folder / RUNNING_LOCK, "A backup is being put back. Wait until it is done.", shared=True
            ):
                if not options.demo:
                    backups.start()
                uvicorn.run(api, host="127.0.0.1", port=options.port, log_level="warning")
        case "demo":
            return _collect(_invented(options.count), DEMO_AREAS, HomeType, database, invented_registers)
        case "collect":
            if not options.areas:
                parser.error("name at least one --postcode or --municipality")
            home_types = options.home_types or DEFAULT_HOME_TYPES
            return _collect(enabled_sources(settings), options.areas, home_types, database, registers)
    return 0


if __name__ == "__main__":
    sys.exit(main())
