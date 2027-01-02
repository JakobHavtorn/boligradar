"""The endpoints for the road network."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel

from boligradar.app.home_page.views import DownloadView
from boligradar.app.storage.road_store import Roads
from boligradar.model import Sentence
from boligradar.registers.daycares import CREDIT as DAYCARE_CREDIT
from boligradar.travel.network import CREDIT
from boligradar.travel.rejseplanen import CREDIT as TIMETABLE_CREDIT


class InstalledRoadsView(BaseModel):
    day: date  # of the data
    size: int  # bytes
    all_daycares: bool  # Without, the map lacks about half of them.


class InstalledTimetablesView(BaseModel):
    downloaded: date
    first: date  # the first day that the timetables cover
    last: date
    weekday: date  # the normal weekday that the travel times by public transport use


class TimetablesView(BaseModel):
    installed: InstalledTimetablesView | None
    download: DownloadView | None  # as with the roads
    problem: Sentence | None
    needs_roads: bool  # The timetables build the network again from its roads.
    credit: str


class RoadsView(BaseModel):
    installed: InstalledRoadsView | None
    # None when no download runs. When all bytes are there, the network is being built.
    download: DownloadView | None
    problem: Sentence | None  # why the last download failed
    credit: str


def road_routes(roads: Roads) -> APIRouter:
    routes = APIRouter(prefix="/api/roads")

    @routes.get("")
    def get_roads() -> RoadsView:
        network, progress = roads.network(), roads.download.progress
        return RoadsView(
            installed=network
            and InstalledRoadsView(
                day=network.info.day, size=network.info.size, all_daycares=network.info.all_daycares
            ),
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

    @routes.get("/timetables")
    def get_timetables() -> TimetablesView:
        network, progress = roads.network(), roads.timetables.progress
        timetables = network and network.info.timetables
        return TimetablesView(
            installed=timetables
            and InstalledTimetablesView(
                downloaded=timetables.downloaded,
                first=timetables.first,
                last=timetables.last,
                weekday=timetables.weekday,
            ),
            download=progress and DownloadView(**progress._asdict()),
            problem=roads.timetables.problem,
            needs_roads=network is None,
            credit=TIMETABLE_CREDIT,
        )

    @routes.post("/timetables/download", status_code=202)
    def start_timetables() -> TimetablesView:
        roads.timetables.start()
        return get_timetables()

    @routes.delete("/timetables/download", status_code=202)
    def stop_timetables() -> TimetablesView:
        roads.timetables.stop()
        return get_timetables()

    return routes
