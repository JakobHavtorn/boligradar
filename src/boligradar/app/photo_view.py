"""What the page shows of the photos of a home, and the endpoint for the files."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from boligradar.app.photo_desk import PhotoDesk
from boligradar.app.photo_files import MEDIA_TYPE, PhotoFiles
from boligradar.facts import FactType
from boligradar.model import Confidence, FactValue, Home


class SeenView(BaseModel):
    """What a model saw in one photo."""

    key: str
    label: str
    value: FactValue
    confidence: Confidence
    photo: str | None  # the path of the file. None when we no longer have it.
    caption: str | None  # what the agent calls the photo
    counts: bool  # whether nothing better states the fact


class PhotosView(BaseModel):
    offered: int  # how many photos the listing has
    looked: datetime | None
    model: str | None
    shown: int  # how many the model got
    seen: list[SeenView]
    not_seen: list[str]  # the labels of what the model looked for and no photo shows
    has_new: bool  # whether the model can still learn something from the photos

    @classmethod
    def of(cls, home: Home, desk: PhotoDesk, catalogue: Mapping[str, FactType]) -> PhotosView:
        listing_ids = [one.id for one in home.ranked]
        photos = desk.store.of_listings(listing_ids)
        offered = next((photos[one] for one in listing_ids if one in photos), [])
        look = next((one.photo_reading for one in home.ranked if one.photo_reading), None)
        captions = {one.url: one.caption for some in photos.values() for one in some}
        seen, not_seen = [], []
        for key in look.found.asked if look else ():
            fact, one = catalogue.get(key), look and look.found.facts.get(key)
            if fact is None:
                continue
            if not one:
                not_seen.append(fact.label)
                continue
            name = desk.files.name(one.photo)
            counted = home.facts.get(key)
            seen.append(
                SeenView(
                    key=key,
                    label=fact.label,
                    value=one.value,
                    confidence=one.confidence,
                    photo=f"/api/photos/{name}" if desk.files.find(name) else None,
                    caption=captions.get(one.photo),
                    counts=counted is not None and counted.photo == one.photo,
                )
            )
        return cls(
            offered=len(offered),
            looked=look and look.at,
            model=look and look.model,
            shown=look.shown if look else 0,
            seen=seen,
            not_seen=not_seen,
            has_new=home.id in desk.unseen([home], catalogue),
        )


def photo_routes(files: PhotoFiles) -> APIRouter:
    routes = APIRouter(prefix="/api/photos")

    @routes.get("/{name}")
    def get_photo(name: str) -> FileResponse:
        file = files.find(name)
        if file is None:
            raise HTTPException(404, "There is no such photo.")
        return FileResponse(file, media_type=MEDIA_TYPE, headers={"X-Content-Type-Options": "nosniff"})

    return routes
