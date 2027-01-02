"""The local web API and the web page."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from boligradar.app.assistant.question_desk import QuestionDesk
from boligradar.app.assistant.question_topics import Topics
from boligradar.app.assistant.viewing_desk import ViewingDesk
from boligradar.app.backup_keeper import BackupKeeper, backup_routes
from boligradar.app.collecting.collector import Collector
from boligradar.app.collecting.keep_fresh import KeepFresh
from boligradar.app.home_page.home_desk import HomeDesk
from boligradar.app.home_page.photo_view import photo_routes
from boligradar.app.judging.news import NewsDesk
from boligradar.app.keys import DEMO_KEYS, KeyCheck, KeyDesk
from boligradar.app.reading.auto_reader import AutoReader
from boligradar.app.reading.document_desk import DocumentDesk
from boligradar.app.reading.document_reader import DocumentReader
from boligradar.app.reading.measure_desk import MeasureDesk
from boligradar.app.reading.model_desk import ModelDesk
from boligradar.app.reading.plan_fetcher import PlanClient, PlanFetcher
from boligradar.app.reading.reading_desk import ReadingDesk
from boligradar.app.reading.report_inbox import ReportInbox
from boligradar.app.reading.sign_ins import SignIns
from boligradar.app.running import NAME
from boligradar.app.storage.address_store import Addresses
from boligradar.app.storage.border_store import BorderStore
from boligradar.app.storage.correction_store import CorrectionStore
from boligradar.app.storage.database import Database
from boligradar.app.storage.document_files import DOCUMENTS_FOLDER, DocumentFiles
from boligradar.app.storage.document_store import DocumentStore
from boligradar.app.storage.exchange_store import ExchangeStore
from boligradar.app.storage.home_reading_store import HomeReadingStore
from boligradar.app.storage.label_store import LabelStore
from boligradar.app.storage.language_store import LanguageStore
from boligradar.app.storage.map_store import MapStore
from boligradar.app.storage.photo_files import PhotoClient
from boligradar.app.storage.reading_store import ReadingStore
from boligradar.app.storage.road_store import Roads
from boligradar.app.storage.run_store import RunStore
from boligradar.app.storage.settings import Settings
from boligradar.app.storage.tag_store import TagStore
from boligradar.app.web.collection_api import collection_routes
from boligradar.app.web.document_api import document_routes
from boligradar.app.web.drawing_api import Postcodes, drawing_routes
from boligradar.app.web.home_api import home_routes
from boligradar.app.web.key_api import key_routes
from boligradar.app.web.label_api import label_routes
from boligradar.app.web.language_api import language_routes
from boligradar.app.web.map_api import map_routes
from boligradar.app.web.model_api import model_routes
from boligradar.app.web.overlay_api import OverlayService, overlay_routes
from boligradar.app.web.own_question_api import own_question_routes
from boligradar.app.web.place_api import place_routes
from boligradar.app.web.plan_api import local_plan_routes
from boligradar.app.web.question_api import question_routes
from boligradar.app.web.reading_api import (
    auto_reading_routes,
    day_of_reading_routes,
    fact_routes,
    reading_routes,
)
from boligradar.app.web.report_api import report_routes
from boligradar.app.web.road_api import road_routes
from boligradar.app.web.sale_api import sale_routes
from boligradar.app.web.search_api import search_routes
from boligradar.app.web.suggestion_api import suggestion_routes
from boligradar.app.web.tag_api import tag_routes
from boligradar.app.web.viewing_api import viewing_routes
from boligradar.app.web.work_api import work_routes
from boligradar.model import TextKey, sentence
from boligradar.sources import local_plans
from boligradar.sources.local_plans import LocalPlanClient
from boligradar.sources.photos import SERVERS as PHOTO_SERVERS
from boligradar.sources.polite import PoliteClient

PAGE_FOLDER = Path(__file__).parents[1] / "page"
# The files that make the page an app that a browser can install, with their type and headers.
# The browser must see a new worker at once, so that an update of the program is seen at once too.
_FRESH = {"Cache-Control": "no-cache"}
APP_FILES: dict[str, tuple[str, dict[str, str]]] = {
    "manifest.webmanifest": ("application/manifest+json", _FRESH),
    "worker.js": ("text/javascript", _FRESH),
    "not-running.html": ("text/html", _FRESH),
    "icon.svg": ("image/svg+xml", {}),
    "icon-192.png": ("image/png", {}),
    "icon-512.png": ("image/png", {}),
    "icon-maskable-512.png": ("image/png", {}),
    "apple-touch-icon.png": ("image/png", {}),
}
LOCAL_NAMES = {"localhost", "127.0.0.1", "[::1]"}
# The page is local: it loads everything from this server, except the photos of the listings, which stay with
# the agents. With this policy, the browser refuses anything else, so a library that needs the internet fails
# at once. A link that the user follows still works.
ONLY_THIS_COMPUTER = "; ".join(
    [
        "default-src 'self'",
        " ".join(["img-src 'self' data: blob:", *(f"https://{server}" for server in PHOTO_SERVERS)]),
        "worker-src 'self' blob:",
        "style-src 'self' 'unsafe-inline'",  # React and the map set styles on elements
        "object-src 'none'",
        "base-uri 'none'",
        "frame-ancestors 'none'",
    ]
)


def say_the_detail(_: Request, error: Exception) -> JSONResponse:
    """A sentence of the detail goes out as its key and its values, so that the page writes it in the
    language that the user chose."""
    assert isinstance(error, HTTPException)
    detail = error.detail.model_dump() if isinstance(error.detail, BaseModel) else error.detail
    return JSONResponse({"detail": detail}, status_code=error.status_code, headers=error.headers)


def is_local_request(host: str, origin: str | None) -> bool:
    """Whether a request comes from this tool's own page.

    A website in the user's browser can send requests to localhost. A foreign `Origin` shows that.
    A foreign `Host` shows a name that someone pointed at this computer.
    """
    name = host.rsplit(":", 1)[0] if not host.endswith("]") else host
    if name.lower() not in LOCAL_NAMES:
        return False
    return origin is None or urlsplit(origin).netloc.lower() == host.lower()


class Services(NamedTuple):
    """What the page asks on the internet, without the collector."""

    addresses: Addresses
    postcodes: Postcodes
    keys: Mapping[str, KeyCheck]  # by the id of the key
    photo_client: Callable[[str], PhotoClient] = PoliteClient  # gets photos from one site
    # Gets the documents of local plans. It calls what it is given to wait.
    plan_client: Callable[[Callable[[float], None]], PlanClient] = LocalPlanClient
    # None: this run has no overlays. The page then shows no switches for them.
    overlays: OverlayService | None = None


def create_api(
    database: Database,
    settings: Settings,
    collector: Collector,
    maps: MapStore,
    roads: Roads,
    services: Services,
    sign_ins: SignIns,
    page_folder: Path = PAGE_FOLDER,
    *,
    is_demo: bool = False,
    backups: BackupKeeper | None = None,
) -> FastAPI:
    """`is_demo` gives the tools of the model the invented roads too."""
    desk = HomeDesk.of(database, settings, roads, services.photo_client)
    searches, homes, home_readings, assessor = (
        desk.searches,
        desk.homes,
        desk.readings,
        desk.assessor,
    )
    news = NewsDesk(database, homes, assessor)
    languages = LanguageStore(database)
    model = ModelDesk(database, sign_ins)
    readings = ReadingStore(database)
    # The page can choose how many homes the model reads at the same time; without a choice the settings
    # count.
    reader = ReadingDesk(
        homes,
        home_readings,
        desk.questions,
        model,
        desk.photos,
        at_once=readings.at_once() or settings.model.readings_at_once,
    )
    documents = DocumentDesk(
        homes,
        DocumentStore(database),
        DocumentFiles(database.folder / DOCUMENTS_FOLDER),
        model,
        language=languages.get,
    )
    measuring = MeasureDesk(
        LabelStore(database),
        homes,
        desk.questions,
        desk.photos,
        HomeReadingStore(database),
        model,
    )
    auto = AutoReader(
        homes,
        searches,
        assessor,
        readings,
        home_readings,
        desk.photos,
        desk.questions,
        model,
        reader,
        lambda: collector.is_running,
        settings.model.readings_per_day,
    )

    plans = PlanFetcher(
        database,
        homes,
        searches,
        assessor,
        documents,
        services.plan_client,
        lambda: collector.is_running,
        is_on=settings.is_enabled(local_plans.NAME),
    )

    document_reader = DocumentReader(
        database, homes, documents, model, settings.model.plans_per_day, language=languages.get
    )

    def after_collecting() -> None:
        auto.wake()
        plans.wake()
        desk.photos.tidy()  # The last one, so that a fault of the disk stops nothing else.

    collector.on_done = after_collecting

    keep_fresh = KeepFresh(lambda: collector.collect_due(searches.wanted()))

    @asynccontextmanager
    async def collect_at_start(_: FastAPI) -> AsyncIterator[None]:
        collector.collect_due(searches.wanted())
        keep_fresh.start()
        auto.wake()
        plans.start()
        document_reader.start()
        yield
        keep_fresh.stop()
        plans.close()
        document_reader.close()

    api = FastAPI(
        title="Boligradar",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
        lifespan=collect_at_start,
    )

    @api.exception_handler(RequestValidationError)
    def say_what_is_wrong(_: Request, error: Exception) -> JSONResponse:
        """Without what was sent, because that can be a key."""
        assert isinstance(error, RequestValidationError)
        found = [{"loc": one["loc"], "msg": one["msg"]} for one in error.errors()]
        return JSONResponse({"detail": found}, status_code=422)

    api.add_exception_handler(HTTPException, say_the_detail)

    @api.middleware("http")
    async def only_local(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        if not is_local_request(request.headers.get("host", ""), request.headers.get("origin")):
            return PlainTextResponse("This tool only answers its own page.", status_code=403)
        return await call_next(request)

    tags = TagStore(database)
    api.include_router(
        search_routes(
            searches, homes, settings, assessor, news, collector, desk.travel, desk.questions, measuring, tags
        )
    )
    api.include_router(home_routes(database, desk, news, reader, documents))
    topics = Topics(desk, database.folder, is_demo=is_demo)
    api.include_router(language_routes(languages))
    api.include_router(tag_routes(tags))
    questions = QuestionDesk(
        ExchangeStore(database), model, topics.of, topics.fingerprint, language=languages.get
    )
    api.include_router(question_routes(searches, homes, questions))
    api.include_router(
        viewing_routes(searches, homes, ViewingDesk(database, desk, model, language=languages.get))
    )
    api.include_router(sale_routes(homes, desk.sales))
    api.include_router(collection_routes(searches, homes, RunStore(database), collector))

    api.include_router(drawing_routes(services.postcodes, homes, collector))
    key_folder = database.folder / DEMO_KEYS if is_demo else database.folder
    api.include_router(key_routes(KeyDesk(database, key_folder, services.keys, collector.look_up)))
    api.include_router(map_routes(BorderStore(database), maps))
    api.include_router(overlay_routes(services.overlays))
    api.include_router(road_routes(roads))
    api.include_router(place_routes(services.addresses))
    api.include_router(model_routes(model))
    api.include_router(reading_routes(homes, reader))
    api.include_router(photo_routes(desk.photos.files))
    api.include_router(label_routes(homes, measuring, desk.photos.files))
    api.include_router(document_routes(homes, documents))
    api.include_router(report_routes(ReportInbox(database, homes, searches, documents)))
    api.include_router(local_plan_routes(plans))
    api.include_router(auto_reading_routes(searches, auto, reader))
    api.include_router(day_of_reading_routes(auto))
    api.include_router(own_question_routes(desk.questions, searches, homes, auto))
    api.include_router(suggestion_routes(desk.questions, model, languages))
    api.include_router(fact_routes(homes, CorrectionStore(database), desk.questions))
    api.include_router(
        work_routes(collector, plans, reader, auto, documents, document_reader, questions, maps, roads, homes)
    )
    if backups:
        api.include_router(backup_routes(backups))

    @api.get("/api/about")
    def about() -> dict[str, str]:
        """So that a second start of the program knows that this one runs."""
        return {"name": NAME}

    @api.get("/api/{_:path}")
    def unknown_endpoint() -> None:
        raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_ENDPOINT))

    if page_folder.exists():
        api.mount("/assets", StaticFiles(directory=page_folder / "assets"), name="assets")

        @api.get("/{path:path}")
        def page(path: str) -> FileResponse:
            """A file of the app, such as its manifest. Every other path is a view inside the page."""
            headers = {"Content-Security-Policy": ONLY_THIS_COMPUTER}
            if path in APP_FILES:
                media_type, extra = APP_FILES[path]
                return FileResponse(page_folder / path, media_type=media_type, headers=headers | extra)
            return FileResponse(page_folder / "index.html", headers=headers)

    return api
