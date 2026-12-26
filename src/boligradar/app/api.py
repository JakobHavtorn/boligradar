"""The local web API and the web page."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from boligradar.app.database import Database
from boligradar.app.home_store import HomeStore
from boligradar.app.views import HomeView
from boligradar.model import Status

PAGE_FOLDER = Path(__file__).parent / "page"
LOCAL_NAMES = {"localhost", "127.0.0.1", "[::1]"}


def is_local_request(host: str, origin: str | None) -> bool:
    """Whether a request comes from this tool's own page.

    A website in the user's browser can send requests to localhost. A foreign `Origin` shows that.
    A foreign `Host` shows a name that someone pointed at this computer.
    """
    name = host.rsplit(":", 1)[0] if not host.endswith("]") else host
    if name.lower() not in LOCAL_NAMES:
        return False
    return origin is None or urlsplit(origin).netloc.lower() == host.lower()


def create_api(database: Database, page_folder: Path = PAGE_FOLDER) -> FastAPI:
    api = FastAPI(title="Boligradar", docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)

    homes = HomeStore(database)

    @api.middleware("http")
    async def only_local(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        if not is_local_request(request.headers.get("host", ""), request.headers.get("origin")):
            return PlainTextResponse("This tool only answers its own page.", status_code=403)
        return await call_next(request)

    @api.get("/api/homes")
    def list_homes() -> list[HomeView]:
        return [HomeView.of(home) for home in homes.all() if home.status is Status.FOR_SALE]

    @api.get("/api/homes/{home_id}")
    def get_home(home_id: int) -> HomeView:
        home = homes.get(home_id)
        if home is None:
            raise HTTPException(404, "There is no such home.")
        return HomeView.of(home)

    @api.get("/api/{_:path}")
    def unknown_endpoint() -> None:
        raise HTTPException(404, "There is no such endpoint.")

    if page_folder.exists():
        api.mount("/assets", StaticFiles(directory=page_folder / "assets"), name="assets")

        @api.get("/{_:path}")
        def page() -> FileResponse:
            """Every other path is a view inside the page."""
            return FileResponse(page_folder / "index.html")

    return api
