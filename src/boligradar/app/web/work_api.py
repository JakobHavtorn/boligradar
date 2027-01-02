"""The endpoint for all that the tool does in the background: fetching, asking, reading and answering."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from boligradar.app.assistant.question_desk import QuestionDesk
from boligradar.app.collecting.collector import Collector
from boligradar.app.reading.auto_reader import AutoReader
from boligradar.app.reading.document_desk import DocumentDesk
from boligradar.app.reading.document_reader import DocumentReader
from boligradar.app.reading.plan_fetcher import PlanFetcher
from boligradar.app.reading.reading_desk import ReadingDesk
from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.map_store import MapStore
from boligradar.app.storage.road_store import Roads
from boligradar.app.work import Queue
from boligradar.model import Area, Sentence


class ItemView(BaseModel):
    """One thing that runs now. What it is about depends on the job."""

    home: int | None = None
    street: str | None = None
    document: int | None = None
    name: str | None = None  # of the document
    source: str | None = None
    area: Area | None = None
    done: int = 0  # pages, homes or bytes
    total: int = 0  # 0 while nobody knows it


class JobView(BaseModel):
    kind: Literal["collecting", "registers", "plans", "homes", "documents", "questions", "map", "roads"]
    items: list[ItemView] = []  # Empty while it only waits.
    waiting: int = 0
    reason: Sentence | None = None  # why it does not continue, or what went wrong last
    until: datetime | None = None


def work_routes(
    collector: Collector,
    plans: PlanFetcher,
    reader: ReadingDesk,
    auto: AutoReader,
    documents: DocumentDesk,
    document_reader: DocumentReader,
    questions: QuestionDesk,
    maps: MapStore,
    roads: Roads,
    homes: HomeStore,
) -> APIRouter:
    routes = APIRouter(prefix="/api/work")

    def about(home_id: int | None) -> ItemView:
        home = homes.get(home_id) if home_id is not None else None
        return ItemView(home=home_id, street=home and home.address.street)

    def collecting() -> JobView:
        now, items = collector.activity, []
        if now:
            of = now.progress
            items = [ItemView(source=now.source, area=now.area, done=of.pages_read, total=of.pages or 0)]
        return JobView(kind="collecting", items=items, waiting=collector.waiting, reason=collector.problem)

    def registers() -> JobView:
        now = collector.checking
        items = [ItemView(done=now.done, total=now.all)] if now else []
        return JobView(kind="registers", items=items, reason=collector.register_problem)

    def reading_homes() -> JobView:
        reading, queue = reader.reading, auto.queue()
        # The homes that the model reads now still count as unread.
        return _job(
            "homes",
            [about(one) for one in reading],
            Queue(max(queue.waiting - len(reading), 0)),
        )

    def reading_documents() -> Iterator[ItemView]:
        for document_id, pages in documents.reading().items():
            if found := documents.find(document_id):
                home, one = found
                yield ItemView(
                    home=home.id,
                    street=home.address.street,
                    document=document_id,
                    name=one.name,
                    done=pages,
                    total=one.pages,
                )

    def download(kind: Literal["map", "roads"], of: MapStore | Roads) -> JobView:
        now = of.download.progress
        items = [ItemView(done=now.done, total=now.total)] if now else []
        return JobView(kind=kind, items=items, reason=of.download.problem)

    @routes.get("")
    def get_work() -> list[JobView]:
        """The jobs that run or wait, or that a fault ended."""
        jobs = [
            collecting(),
            registers(),
            _job("plans", [ItemView()] if plans.progress().is_fetching else [], plans.queue()),
            reading_homes(),
            _job("documents", list(reading_documents()), document_reader.queue()),
            JobView(kind="questions", items=[about(one.home_id) for one in questions.answering()]),
            download("map", maps),
            download("roads", roads),
        ]
        return [one for one in jobs if one.items or one.waiting or one.reason]

    return routes


def _job(kind: Literal["plans", "homes", "documents"], items: list[ItemView], queue: Queue) -> JobView:
    return JobView(kind=kind, items=items, waiting=queue.waiting, reason=queue.reason, until=queue.until)
