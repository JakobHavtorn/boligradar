"""The local web API and the web page."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable, Iterable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from boligradar.app.address_store import Addresses
from boligradar.app.auto_reader import AutoReader
from boligradar.app.border_store import BorderStore
from boligradar.app.collection_api import collection_routes
from boligradar.app.collector import Collector
from boligradar.app.correction_store import CorrectionStore
from boligradar.app.database import Database
from boligradar.app.drawing_api import Postcodes, drawing_routes
from boligradar.app.exchange_store import ExchangeStore, LookUp
from boligradar.app.home_api import home_routes
from boligradar.app.home_desk import HomeDesk
from boligradar.app.home_tools import HomeTools
from boligradar.app.key_api import KeyCheck, key_routes
from boligradar.app.map_api import map_routes
from boligradar.app.map_store import MapStore
from boligradar.app.model_api import model_routes
from boligradar.app.model_desk import ModelDesk
from boligradar.app.news import NewsDesk
from boligradar.app.own_question_api import own_question_routes
from boligradar.app.place_api import place_routes
from boligradar.app.question_api import question_routes
from boligradar.app.question_desk import QuestionDesk
from boligradar.app.reading_api import auto_reading_routes, fact_routes, reading_routes
from boligradar.app.reading_desk import ReadingDesk
from boligradar.app.road_api import road_routes
from boligradar.app.road_store import Roads
from boligradar.app.run_store import RunStore
from boligradar.app.sale_api import sale_routes
from boligradar.app.search_api import search_routes
from boligradar.app.settings import Settings
from boligradar.app.suggestion_api import suggestion_routes
from boligradar.app.tool_server import command_for
from boligradar.app.viewing_api import viewing_routes
from boligradar.app.viewing_desk import ViewingDesk
from boligradar.extraction.harness import Harness, ToolServer

PAGE_FOLDER = Path(__file__).parent / "page"
LOCAL_NAMES = {"localhost", "127.0.0.1", "[::1]"}
# The page is local: it loads everything from this server. With this policy, the browser refuses anything
# else, so a library that needs the internet fails at once. A link that the user follows still works.
ONLY_THIS_COMPUTER = "; ".join(
    [
        "default-src 'self'",
        "img-src 'self' data: blob:",
        "worker-src 'self' blob:",
        "style-src 'self' 'unsafe-inline'",  # React and the map set styles on elements
        "object-src 'none'",
        "base-uri 'none'",
        "frame-ancestors 'none'",
    ]
)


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
    """The public registers that the page asks while the user waits."""

    addresses: Addresses
    postcodes: Postcodes
    key: KeyCheck


def create_api(
    database: Database,
    settings: Settings,
    collector: Collector,
    maps: MapStore,
    roads: Roads,
    services: Services,
    harness: Harness,
    page_folder: Path = PAGE_FOLDER,
    *,
    is_demo: bool = False,
) -> FastAPI:
    """`is_demo` gives the tools of the model the invented roads too."""
    desk = HomeDesk.of(database, settings, roads)
    searches, homes, readings, assessor = desk.searches, desk.homes, desk.readings, desk.assessor
    news = NewsDesk(database, homes, assessor)
    model = ModelDesk(database, harness, settings.model)
    reader = ReadingDesk(homes, readings, desk.questions, model)
    auto = AutoReader(
        homes,
        searches,
        assessor,
        readings,
        desk.questions,
        model,
        reader,
        lambda: collector.is_running,
        settings.model.readings_per_day,
    )
    collector.on_done = auto.wake

    def tools_for(home_id: int, search_id: int, is_private_open: bool) -> ToolServer:
        return command_for(
            database.folder, home_id, search_id, is_private_open=is_private_open, is_demo=is_demo
        )

    def fingerprint(home_id: int, search_id: int, is_private_open: bool, look_ups: Iterable[LookUp]) -> str:
        tools = HomeTools(desk, home_id, search_id, is_private_open=is_private_open)
        return tools.fingerprint(look_ups)

    @asynccontextmanager
    async def collect_at_start(_: FastAPI) -> AsyncIterator[None]:
        collector.collect_due(searches.wanted())
        auto.wake()
        yield

    api = FastAPI(
        title="Boligradar",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
        lifespan=collect_at_start,
    )

    @api.middleware("http")
    async def only_local(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        if not is_local_request(request.headers.get("host", ""), request.headers.get("origin")):
            return PlainTextResponse("This tool only answers its own page.", status_code=403)
        return await call_next(request)

    api.include_router(
        search_routes(searches, homes, settings, assessor, news, collector, desk.travel, desk.questions)
    )
    api.include_router(home_routes(database, desk, news, reader, settings.people))
    questions = QuestionDesk(ExchangeStore(database), desk.questions, model, tools_for, fingerprint)
    api.include_router(question_routes(searches, homes, questions))
    api.include_router(viewing_routes(searches, homes, ViewingDesk(database, desk, model)))
    api.include_router(sale_routes(homes, desk.sales))
    api.include_router(collection_routes(searches, homes, RunStore(database), collector))

    api.include_router(drawing_routes(services.postcodes, homes, collector))
    api.include_router(key_routes(services.key, collector))
    api.include_router(map_routes(BorderStore(database), maps))
    api.include_router(road_routes(roads))
    api.include_router(place_routes(services.addresses))
    api.include_router(model_routes(model, settings.model))
    api.include_router(reading_routes(homes, reader))
    api.include_router(auto_reading_routes(searches, auto, reader))
    api.include_router(own_question_routes(desk.questions, searches, homes, readings, auto))
    api.include_router(suggestion_routes(desk.questions, model))
    api.include_router(fact_routes(homes, CorrectionStore(database), desk.questions))

    @api.get("/api/{_:path}")
    def unknown_endpoint() -> None:
        raise HTTPException(404, "There is no such endpoint.")

    if page_folder.exists():
        api.mount("/assets", StaticFiles(directory=page_folder / "assets"), name="assets")

        @api.get("/{_:path}")
        def page() -> FileResponse:
            """Every other path is a view inside the page."""
            headers = {"Content-Security-Policy": ONLY_THIS_COMPUTER}
            return FileResponse(page_folder / "index.html", headers=headers)

    return api
