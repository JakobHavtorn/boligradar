"""The folder that the tool watches for reports, and the files in it that wait for the user."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from boligradar.app.reading.report_inbox import NotWaiting, ReportInbox, Waiting
from boligradar.app.storage.document_files import NotReadable
from boligradar.model import DocumentKind, ReportPart, unkeyed


class FolderView(BaseModel):
    path: str | None  # None while the tool watches no folder


class ConfirmBody(BaseModel):
    home_id: int
    kind: DocumentKind
    part: ReportPart | None = None  # for an apartment: the apartment itself, or the common property


def report_routes(inbox: ReportInbox) -> APIRouter:
    routes = APIRouter(prefix="/api/reports")

    @routes.get("/folder")
    def get_folder() -> FolderView:
        folder = inbox.folder
        return FolderView(path=str(folder) if folder else None)

    @routes.put("/folder")
    def set_folder(body: FolderView) -> FolderView:
        try:
            inbox.watch(Path(body.path).expanduser() if body.path else None)
        except NotADirectoryError as error:
            raise HTTPException(422, unkeyed(str(error))) from error
        return get_folder()

    @routes.get("/waiting")
    def get_waiting() -> Waiting:
        """Reads the new files of the folder first, page 1 only, with code."""
        return inbox.waiting()

    @routes.post("/waiting/{file_id}", status_code=201)
    def confirm(file_id: int, body: ConfirmBody) -> int:
        """Adds a copy of the file to the home, and gives the id of the document."""
        try:
            return inbox.confirm(file_id, body.home_id, body.kind, body.part)
        except NotWaiting as error:
            raise HTTPException(404, error.why) from error
        except LookupError as error:
            raise HTTPException(404, unkeyed(str(error))) from error
        except NotReadable as error:
            raise HTTPException(422, error.why) from error

    @routes.delete("/waiting/{file_id}", status_code=204)
    def ignore(file_id: int) -> None:
        try:
            inbox.ignore(file_id)
        except NotWaiting as error:
            raise HTTPException(404, error.why) from error

    return routes
