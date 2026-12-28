"""The endpoints for the road network."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel

from boligradar.app.road_store import Roads
from boligradar.app.views import DownloadView
from boligradar.registers.daycares import CREDIT as DAYCARE_CREDIT
from boligradar.travel.network import CREDIT


class InstalledRoadsView(BaseModel):
    day: date  # of the data
    size: int  # bytes
    all_daycares: bool  # Without, the map lacks about half of them.


class RoadsView(BaseModel):
    installed: InstalledRoadsView | None
    # None when no download runs. When all bytes are there, the network is being built.
    download: DownloadView | None
    problem: str | None  # why the last download failed
    credit: str


def road_routes(roads: Roads) -> APIRouter:
    routes = APIRouter(prefix="/api/roads")

    @routes.get("")
    def get_roads() -> RoadsView:
        network, progress = roads.network(), roads.download.progress
        return RoadsView(
            installed=network and InstalledRoadsView(**network.info._asdict()),
            download=progress and DownloadView(**progress._asdict()),
            problem=roads.download.problem,
            credit=f"{CREDIT}. {DAYCARE_CREDIT}" if network and network.info.all_daycares else CREDIT,
        )

    @routes.post("/download", status_code=202)
    def start_download() -> RoadsView:
        roads.download.start()
        return get_roads()

    @routes.delete("/download", status_code=202)
    def stop_download() -> RoadsView:
        roads.download.stop()
        return get_roads()

    return routes
