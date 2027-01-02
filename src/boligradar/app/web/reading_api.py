"""The endpoints to read a home with the model."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from boligradar.app.reading.auto_reader import AutoReader
from boligradar.app.reading.model_desk import ModelOff
from boligradar.app.reading.reading_desk import ReadingDesk
from boligradar.app.storage.correction_store import CorrectionStore
from boligradar.app.storage.home_store import HomeStore, now
from boligradar.app.storage.own_question_store import OwnQuestionStore
from boligradar.app.storage.search_store import SearchStore
from boligradar.app.storage.settings import AT_ONCE, ReadingsPerDay
from boligradar.extraction.harness import HarnessError
from boligradar.facts import fits
from boligradar.model import FactValue, Sentence, TextKey, in_english, sentence


def reading_routes(homes: HomeStore, desk: ReadingDesk) -> APIRouter:
    routes = APIRouter(prefix="/api/homes/{home_id}/reading")

    @routes.post("", status_code=202)
    def read_home(home_id: int) -> None:
        if homes.get(home_id) is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_HOME))
        try:
            desk.read(home_id)
        except (ModelOff, HarnessError) as error:
            raise HTTPException(409, error.why) from error

    @routes.delete("", status_code=204)
    def stop_reading(home_id: int) -> None:
        desk.stop(home_id)

    return routes


class AutoReadingView(BaseModel):
    """How far the readings without a press are, for one search."""

    waiting: int  # homes that fit the search, and that nobody has read as they are now
    skipped: int  # Those whose reading failed, or that the user stopped. They do not count as waiting.
    is_reading: bool
    read_today: int  # for all searches together, also those that the user asked for
    limit: int  # homes today
    per_day: int  # what one press adds to the limit of today, and the limit of a new day
    problem: Sentence | None  # why it waits
    until: datetime | None


def auto_reading_routes(searches: SearchStore, auto: AutoReader, desk: ReadingDesk) -> APIRouter:
    routes = APIRouter(prefix="/api/searches/{search_id}/readings")

    @routes.get("")
    def get_readings(search_id: int) -> AutoReadingView:
        search = searches.get(search_id)
        if search is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_SEARCH))
        if search.reads_texts:
            auto.wake()  # A new day has a new limit, and a pause ends.
        pause, unread = auto.pause, auto.unread(search_id, search)
        return AutoReadingView(
            waiting=len(unread.waiting),
            skipped=len(unread.skipped),
            is_reading=desk.is_reading,
            read_today=auto.read_today(),
            limit=auto.limit,
            per_day=auto.per_day,
            problem=pause and pause.reason,
            until=pause and pause.until,
        )

    @routes.post("", status_code=202)
    def try_again(search_id: int) -> None:
        """Read again after a fault, also the homes that failed."""
        auto.resume()

    return routes


class DayOfReadingView(BaseModel):
    """How many homes the model read today, for all searches together."""

    waiting: int
    read_today: int
    limit: int
    per_day: int
    at_once: int  # how many homes the model reads at the same time


class AtOnceBody(BaseModel):
    homes: AT_ONCE  # how many homes the model may read at the same time


class PerDayView(BaseModel):
    """How many homes the model may read by itself each day."""

    per_day: ReadingsPerDay


def day_of_reading_routes(auto: AutoReader) -> APIRouter:
    routes = APIRouter(prefix="/api/readings")

    @routes.get("")
    def get_day() -> DayOfReadingView:
        return DayOfReadingView(
            waiting=auto.queue().waiting,
            read_today=auto.read_today(),
            limit=auto.limit,
            per_day=auto.per_day,
            at_once=auto.at_once,
        )

    @routes.post("/more", status_code=204)
    def allow_more() -> None:
        """Raise the limit of today, for all searches together, once it is reached."""
        auto.allow_more()

    @routes.put("/at-once", status_code=204)
    def choose_at_once(body: AtOnceBody) -> None:
        """How many homes the model reads at the same time. The choice counts in place of the settings."""
        auto.choose_at_once(body.homes)

    @routes.get("/per-day")
    def get_per_day() -> PerDayView:
        """What the user chose on the page, or else the setting."""
        return PerDayView(per_day=auto.per_day)

    @routes.put("/per-day")
    def choose_per_day(body: PerDayView) -> PerDayView:
        """The choice of the page counts in place of the setting, from now on."""
        auto.choose_per_day(body.per_day)
        return PerDayView(per_day=auto.per_day)

    return routes


class CorrectionBody(BaseModel):
    value: FactValue | None  # None rejects what the model read


def fact_routes(homes: HomeStore, corrections: CorrectionStore, questions: OwnQuestionStore) -> APIRouter:
    """What the user says about the facts that a model read."""
    routes = APIRouter(prefix="/api/homes/{home_id}/facts/{key}")

    @routes.put("", status_code=204)
    def correct(home_id: int, key: str, body: CorrectionBody) -> None:
        fact = questions.facts().get(key)
        if homes.get(home_id) is None or fact is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_HOME_OR_FACT))
        if body.value is not None and not fits(fact, body.value):
            raise HTTPException(422, sentence(TextKey.ERROR_FACT_VALUE, in_english(fact.label)))
        corrections.correct(home_id, key, body.value, now())

    @routes.delete("", status_code=204)
    def take_back(home_id: int, key: str) -> None:
        corrections.take_back(home_id, key)

    return routes
