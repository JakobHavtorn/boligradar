"""The endpoint that serves the photo files that the page shows."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from boligradar.app.storage.photo_files import MEDIA_TYPE, PhotoFiles
from boligradar.model import TextKey, sentence


def photo_routes(files: PhotoFiles) -> APIRouter:
    routes = APIRouter(prefix="/api/photos")

    @routes.get("/{name}")
    def get_photo(name: str) -> FileResponse:
        file = files.find(name)
        if file is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_PHOTO))
        return FileResponse(file, media_type=MEDIA_TYPE, headers={"X-Content-Type-Options": "nosniff"})

    return routes
