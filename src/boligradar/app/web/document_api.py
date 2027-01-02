"""The endpoints for the documents that the user adds to a home."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel

from boligradar.app.reading.document_desk import DocumentDesk
from boligradar.app.reading.model_desk import ModelOff
from boligradar.app.storage.document_files import PDF, NotReadable
from boligradar.app.storage.home_store import HomeStore
from boligradar.extraction.harness import HarnessError
from boligradar.model import DocumentKind, TextKey, sentence, unkeyed

_LARGEST = 60_000_000  # bytes. A long report with photos has 10 to 20 million.
_HEADERS = {"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"}


class ReadBody(BaseModel):
    has_pictures: bool  # whether the model may get pictures of the pages


def document_routes(homes: HomeStore, desk: DocumentDesk) -> APIRouter:
    routes = APIRouter(prefix="/api")

    @routes.post("/homes/{home_id}/documents", status_code=201)
    async def add_document(
        home_id: int, kind: DocumentKind, name: Annotated[str, Query(max_length=200)], request: Request
    ) -> int:
        """Takes the bytes of a PDF file as the body, and gives its id. A model that is on reads it soon."""
        if homes.get(home_id) is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_HOME))
        data = bytearray()
        async for part in request.stream():
            data += part
            if len(data) > _LARGEST:
                raise HTTPException(413, sentence(TextKey.ERROR_FILE_TOO_LARGE))
        try:
            return await run_in_threadpool(desk.add, home_id, kind, name, bytes(data))
        except NotReadable as error:
            raise HTTPException(422, error.why) from error

    @routes.delete("/documents/{document_id}", status_code=204)
    def delete_document(document_id: int) -> None:
        desk.delete(document_id)

    @routes.post("/documents/{document_id}/reading", status_code=202)
    def read_document(document_id: int, body: ReadBody) -> None:
        try:
            desk.read(document_id, has_pictures=body.has_pictures)
        except LookupError as error:
            raise HTTPException(404, unkeyed(str(error))) from error
        except (ModelOff, HarnessError) as error:
            raise HTTPException(409, error.why) from error

    @routes.delete("/documents/{document_id}/reading", status_code=204)
    def stop_reading(document_id: int) -> None:
        desk.stop(document_id)

    @routes.get("/documents/{document_id}/file")
    def get_file(document_id: int) -> FileResponse:
        path = desk.files.path(document_id)
        if not path.exists():
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_DOCUMENT))
        return FileResponse(path, media_type=PDF, headers=_HEADERS)

    @routes.get("/documents/{document_id}/pages/{page}")
    def get_page(document_id: int, page: int) -> Response:
        """A picture of a page, from 1."""
        try:
            picture = desk.files.draw(document_id, page)
        except NotReadable as error:
            raise HTTPException(404, str(error)) from error
        return Response(picture.data, media_type=picture.media_type, headers=_HEADERS)

    return routes
