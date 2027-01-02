"""The folder that the tool watches for reports, and the files in it that wait for the user."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from boligradar.app.reading.report_inbox import (
    DEFAULT_FOLDER,
    NotWaiting,
    ReportInbox,
    Waiting,
    can_choose_folder,
    choose_folder,
)
from boligradar.app.storage.document_files import NotReadable
from boligradar.model import DocumentKind, ReportPart, Sentence, TextKey, sentence, unkeyed


class FolderBody(BaseModel):
    path: str | None


class FolderView(BaseModel):
    path: str | None  # None while the tool watches no folder
    default: str  # the folder that the box holds until the user chooses another
    can_choose: bool  # whether this computer can open the folder window of the system
    note: Sentence | None = None  # what the last change of the folder did, such as making it


class ConfirmBody(BaseModel):
    home_id: int
    kind: DocumentKind
    part: ReportPart | None = None  # for an apartment: the apartment itself, or the common property


def report_routes(inbox: ReportInbox) -> APIRouter:
    routes = APIRouter(prefix="/api/reports")

    @routes.get("/folder")
    def get_folder() -> FolderView:
        folder = inbox.folder
        return FolderView(
            path=str(folder) if folder else None,
            default=DEFAULT_FOLDER,
            can_choose=can_choose_folder(),
        )

    @routes.put("/folder")
    def set_folder(body: FolderBody) -> FolderView:
        try:
            note = inbox.watch(Path(body.path).expanduser() if body.path else None)
        except NotADirectoryError as error:
            raise HTTPException(422, unkeyed(str(error))) from error
        return get_folder().model_copy(update={"note": note})

    @routes.post("/folder/choose")
    def choose() -> FolderView:
        """Opens the folder window of the system. The chosen path lands in the box, unwatched.

        It waits while the window is open, and at most 5 minutes. Nothing changes when the user cancels.
        """
        try:
            folder = choose_folder()
        except OSError as error:
            raise HTTPException(500, sentence(TextKey.REPORTS_PICKER_FAILED, str(error))) from error
        if folder is None:
            return get_folder()  # The user cancelled, so nothing changes.
        return get_folder().model_copy(update={"path": str(folder)})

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
