"""The endpoints for the map: its file, its tiles, and the borders of the regions."""

from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from boligradar.app.home_page.views import DownloadView
from boligradar.app.storage.border_store import BorderStore
from boligradar.app.storage.map_store import MapStore
from boligradar.model import Border, Sentence, TextKey, sentence
from boligradar.registers.borders import BorderRegister
from boligradar.search.search import Region


class InstalledView(BaseModel):
    build: str  # part of the address of each tile, so that a new map never mixes with stored tiles
    day: date
    size: int  # bytes


class MapView(BaseModel):
    installed: InstalledView | None
    download: DownloadView | None  # None when no download runs
    problem: Sentence | None  # why the last download failed


class RegionView(BaseModel):
    """A region of a search, as it stands on the map."""

    name: str
    borders: Border  # of all its postcodes and municipalities together
    missing: list[str]  # the postcodes and municipality codes without a known border


class RegionsView(BaseModel):
    regions: list[RegionView]
    credit: str  # must stand wherever the borders are shown


def map_routes(borders: BorderStore, maps: MapStore) -> APIRouter:
    routes = APIRouter(prefix="/api")

    @routes.get("/map")
    def get_map() -> MapView:
        archive, progress = maps.archive(), maps.download.progress
        installed = archive and InstalledView(
            build=archive.info.build,
            day=datetime.strptime(archive.info.build, "%Y%m%d").date(),
            size=archive.info.size,
        )
        download = progress and DownloadView(**progress._asdict())
        return MapView(installed=installed, download=download, problem=maps.download.problem)

    @routes.post("/map/download", status_code=202)
    def start_download() -> MapView:
        maps.download.start()
        return get_map()

    @routes.delete("/map/download", status_code=202)
    def stop_download() -> MapView:
        maps.download.stop()
        return get_map()

    @routes.get("/map/tiles/{build}/{zoom}/{x}/{y}")
    def get_tile(build: str, zoom: int, x: int, y: int) -> Response:
        archive = maps.archive()
        if archive is None or archive.info.build != build:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_MAP))
        kept = {"Cache-Control": "private, max-age=31536000, immutable"}
        tile = archive.tile(zoom, x, y)
        if tile is None:
            return Response(status_code=204, headers=kept)
        packed = {"Content-Encoding": "gzip"}
        return Response(tile, media_type="application/vnd.mapbox-vector-tile", headers=kept | packed)

    @routes.post("/regions")
    def show_regions(asked: list[Region]) -> RegionsView:
        """The borders of regions that the user may still be editing, without storing them."""
        known = borders.all()
        regions = []
        for region in asked:
            if shape := region.drawing:
                regions.append(RegionView(name=region.name, borders=(((*shape, shape[0]),),), missing=[]))
                continue
            areas = sorted(region.areas, key=str)
            regions.append(
                RegionView(
                    name=region.name,
                    borders=tuple(polygon for area in areas for polygon in known.get(area, ())),
                    missing=[area.code for area in areas if area not in known],
                )
            )
        return RegionsView(regions=regions, credit=BorderRegister.credit)

    return routes
