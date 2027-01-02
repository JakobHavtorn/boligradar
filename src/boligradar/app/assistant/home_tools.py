"""The tools of a model, and what it can look up about one home. It all comes from the page of the home."""

from __future__ import annotations

import hashlib
import json
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Mapping
from decimal import Decimal
from functools import cached_property
from typing import ClassVar, NamedTuple

from pydantic import BaseModel, validate_call

from boligradar.app.home_page.document_view import DocumentView
from boligradar.app.home_page.home_desk import HomeDesk
from boligradar.app.home_page.house_view import (
    AmountView,
    CostsView,
    EstimateLineView,
    HouseView,
    ParkingView,
)
from boligradar.app.home_page.surroundings_view import PartView
from boligradar.app.storage.exchange_store import LookUp
from boligradar.app.storage.photo_files import MEDIA_TYPE, PhotosUnavailable
from boligradar.documents import DOCUMENT_TYPES
from boligradar.extraction.answering import ECHO, PICTURES
from boligradar.extraction.harness import Json, Picture
from boligradar.extraction.reading import texts_of
from boligradar.model import Home, LoanType, Photo, Sale, Sentence, TextKey, in_english
from boligradar.search.fields import Field, fields_with
from boligradar.search.search import Search

_MOST_NEIGHBOURS = 15
_MOST_PICTURES = 6  # at one time


class Refused(Exception):
    """The model may not have this. The text tells it why."""


class Shown(NamedTuple):
    """An answer with pictures. It gets them only when a model looks, and not to compare two answers."""

    photos: tuple[Photo, ...]  # those that the model asked for
    look: Callable[[], tuple[Json, list[Picture]]]  # Raises Refused.


class Tools(ABC):
    """Functions that a model can call. Their docstrings tell it how."""

    SCOPE: ClassVar[str]  # what the tools are about, for a model that asks for more

    @abstractmethod
    def all(self) -> dict[str, Callable[..., Json | Shown]]: ...

    @abstractmethod
    def _stable(self, answer: Json) -> object:
        """An answer without what changes only because a day passed."""

    def fingerprint(self, look_ups: Iterable[LookUp]) -> str:
        """Changes when these tools give another answer."""
        answers, tools = [], self.all()
        for one in look_ups:
            try:
                answer = validate_call(tools[one.tool])(**one.arguments)
            except (Refused, ValueError, TypeError, LookupError) as error:
                answers.append(type(error).__name__)
                continue
            stable = [one.url for one in answer.photos] if isinstance(answer, Shown) else self._stable(answer)
            answers.append(json.dumps(stable))
        return hashlib.sha256("\n".join(answers).encode()).hexdigest()


class HomeTools(Tools):
    """The home, the search and the privacy are fixed, so no question can reach another home."""

    SCOPE = "It is about one home only."

    def __init__(self, desk: HomeDesk, home_id: int, search_id: int, *, is_private_open: bool) -> None:
        """Without `is_private_open`, the model gets nothing that the household wants or wrote."""
        home, search = desk.homes.get(home_id), desk.searches.get(search_id)
        # The questions of the household say what it wishes.
        self._questions = desk.questions.all() if is_private_open else {}
        self._fields = fields_with(self._questions.values())
        if home is None or search is None:
            raise LookupError("There is no such home or search.")
        self._desk = desk
        self._home: Home = home
        self._is_private_open = is_private_open
        # A search without anything in it takes the place of the real one. So no value that depends on the
        # budget, such as the loan, can tell something about it.
        self._search = search if is_private_open else Search(name="Home")
        self._search_id = search_id if is_private_open else None
        self.pictures = tuple(desk.photos.store.of_home(home)) if desk.photos.limit else ()
        self._pictures_left = desk.photos.limit

    @cached_property
    def _view(self) -> HouseView:
        return self._desk.view(self._home, self._search, self._search_id)

    def all(self) -> dict[str, Callable[..., Json | Shown]]:
        return {
            **({"photos": self.photos} if self.pictures else {}),
            "home": self.home,
            "listing_texts": self.listing_texts,
            "costs": self.costs,
            "documents": self.documents,
            "registers": self.registers,
            "distances": self.distances,
            "similar_homes": self.similar_homes,
            "household": self.household,
        }

    def _stable(self, answer: Json) -> object:
        answer.pop("since_the_last_sale", None)
        if isinstance(known := answer.get("known"), dict):
            known.pop(self._named("days_on_market"), None)
        return answer

    def _named(self, key: str) -> str:
        field = self._fields[key]
        name = (
            f"{in_english(field.label)}: {self._questions[key].ask}"
            if field.is_own
            else in_english(field.label)
        )
        return f"{name} ({field.unit})" if field.unit else name

    def _labels(self, keys: Iterable[str]) -> list[str]:
        return [in_english(self._fields[key].label) for key in keys if key in self._fields]

    def home(self) -> Json:
        """The facts of the home: address, price, areas, rooms, years, warnings, price history, earlier sales.

        `unknown` says why a value is missing. That never means "no".
        """
        view = self._view
        known, unknown = {}, {}
        for key in self._fields:
            if key in view.not_applicable:
                continue
            value = view.values[key]
            if value is None:
                unknown[self._named(key)] = reason_in_english(view.reasons[key], self._fields, view.reasons)
            else:
                known[self._named(key)] = value
        return tidy(
            {
                "address": f"{view.street}, {view.postcode} {view.city}",
                "type": view.home_type,
                "status": view.status,
                "sold_by": view.listing.agent or view.listing.source,
                "for_sale_since": view.listing.posted,
                "known": known,
                "estimated_by_boligradar": self._labels(view.estimated),
                "read_by_a_model_in_the_text": self._labels(set(view.from_model) - set(view.from_photo)),
                "seen_by_a_model_in_a_photo_so_less_certain": self._labels(view.from_photo),
                "unknown": unknown,
                "does_not_apply": self._labels(view.not_applicable),
                "garages_and_carports": _parking(view.covered_parking),
                "warnings": [
                    f"{in_english(flag.label)}: {' '.join(in_english(one) for one in flag.reason)}"
                    for flag in view.red_flags
                ],
                "asking_prices": view.prices,
                "earlier_sales": [self._sale(sale) for sale in view.sales],
                "since_the_last_sale": view.since_last_sale and _in_percent(view.since_last_sale),
            }
        )

    def _sale(self, sale: Sale) -> Json:
        return sale.model_dump(mode="json", exclude=None if self._is_private_open else {"note"})

    def listing_texts(self) -> Json:
        """What the estate agents write about the home, usually in Danish. Quote from here."""
        return {**named_texts(self._home)} or {"note": "No listing of this home has a text."}

    def photos(self, numbers: list[int] | None = None) -> Json | Shown:
        """The photos and floor plans of the listing. Without `numbers`, only a list of them.

        Then ask for the pictures that can answer the question, at most 6 at a time, by their numbers.
        """
        if not numbers:
            return {"photos": [self._picture(at) for at in range(1, len(self.pictures) + 1)]}
        chosen = list(dict.fromkeys(numbers))
        if len(chosen) > _MOST_PICTURES:
            raise Refused(f"Ask for at most {_MOST_PICTURES} pictures at a time.")
        if strange := [one for one in chosen if not 1 <= one <= len(self.pictures)]:
            raise Refused(f"There is no picture {strange[0]}. The numbers go from 1 to {len(self.pictures)}.")
        wanted = {self.pictures[one - 1]: one for one in chosen}

        def look() -> tuple[Json, list[Picture]]:
            if len(wanted) > self._pictures_left:
                raise Refused(f"You can get {self._pictures_left} more pictures for this question.")
            try:
                got = self._desk.photos.files.get(list(wanted), lambda: None)
            except PhotosUnavailable as error:
                raise Refused(str(error)) from error
            self._pictures_left -= len(got.photos)
            numbers = [wanted[one.photo] for one in got.photos]
            answer: Json = {PICTURES: [self._picture(one) for one in numbers]}
            if missing := [one for one in chosen if one not in numbers]:
                answer["not_available_now"] = missing
            return answer, [Picture(one.data, MEDIA_TYPE) for one in got.photos]

        return Shown(tuple(wanted), look)

    def _picture(self, number: int) -> Json:
        photo = self.pictures[number - 1]
        kind = "floor plan" if photo.is_floor_plan else "photo"
        # The caption comes from the page of an agent, so it is short.
        return {"number": number, "kind": kind, "the_agent_calls_it": (photo.caption or "")[:60] or None}

    def costs(
        self,
        extra_cash: float | None = None,
        price: float | None = None,
        interest_rate: float | None = None,
        term_years: int | None = None,
        loan_type: LoanType | None = None,
    ) -> Json:
        """The monthly cost, the loan and the cost to buy, in kr. Without arguments, as the page shows them.

        Give arguments for "what if": `extra_cash` is what the household puts in more than now (less than 0 is
        less), `price` is another price than the asking price, `interest_rate` is in percent per year.
        `change_from_now` then has the differences, so never calculate them.
        """
        budget = self._search.budget
        now = CostsView.of(self._desk.assessor.costs(self._home, self._search))
        loan = {"interest_rate": interest_rate, "term_years": term_years, "type": loan_type}
        chosen = {key: value for key, value in loan.items() if value is not None}
        given = {"extra_cash": extra_cash, "price": price, **chosen}
        is_changed = any(value is not None for value in given.values())
        cash = (budget.cash or Decimal(0)) + Decimal(str(extra_cash or 0))
        if cash < 0 or (price is not None and price <= 0):
            raise Refused("The cash cannot be below 0, and the price must be above 0.")
        # Validated like the form of the search, so a strange rate or term is refused.
        other = type(budget).model_validate(
            budget.model_dump() | {"cash": cash, "loan": budget.loan.model_dump() | chosen}
        )
        view = CostsView.of(
            self._desk.assessor.costs(
                self._home,
                self._search.model_copy(update={"budget": other}),
                None if price is None else Decimal(str(price)),
            )
        )
        answer: Json = {
            ECHO: {key: value for key, value in given.items() if value is not None},
            "monthly": _amounts(view.monthly),
            "monthly_total": view.monthly_total,
            "monthly_total_of_the_known_parts": view.monthly_known,
            "monthly_parts_that_nobody_knows": [in_english(one) for one in view.monthly_missing],
            "loan": view.loan,
            "mortgage": view.mortgage,
            "bank_loan": view.bank_loan,
            "costs_to_buy": _amounts(view.purchase),
            "remarks": [f"{in_english(one.label)}: {in_english(one.text)}" for one in view.remarks],
            "our_estimates_for_each_year": {
                "owner_cost": _yearly(view.owner_cost),
                "maintenance": _yearly(view.maintenance),
                "heating": _yearly(view.heating),
            },
        }
        if not self._is_private_open:
            answer["note"] = "The household keeps its budget private. So this counts with no cash of its own."
        if extra_cash is None:
            answer["cash_that_the_household_puts_in"] = float(cash)
        else:
            answer[ECHO]["cash_with_that"] = float(cash)
        if is_changed:
            answer["change_from_now"] = {
                "monthly": _difference(view.monthly_known, now.monthly_known),
                "loan": _difference(view.loan, now.loan),
            }
        return tidy(answer)

    def documents(self) -> Json:
        """What a model found in the documents of the household, such as a condition report or a plan.

        Each finding has its grade, in the scale of the report, and its page. Quote from here. A report
        that is "not added", and a page that is not read, is unknown. That is never "no remarks".
        """
        answer: Json = {}
        for kind, type_ in DOCUMENT_TYPES.items():
            given = [one for one in self._view.documents if one.kind is kind and not one.is_replaced]
            answer[in_english(type_.label)] = [_document(one) for one in given] or "not added, so not checked"
        return tidy(answer)

    def registers(self) -> Json:
        """What public registers say: buildings, land, local plans, water, soil, noise, valuation, and the
        protection of buildings (`heritage`) and of nature on the plot and near it (`nature`).

        `open_water` has the lakes and streams within 100 m, protected or not. A small garden pond is on no
        map, so it can still be there.
        A part that has not been checked is unknown. That is never "no risk". A part that does not apply is
        one that nobody will ever check.
        """
        view = self._view.surroundings
        if not view.can_check:
            return {"note": "Not checked, because the address register has not found this home."}
        left_out: dict[str, str] = {}
        if not view.has_building:
            left_out["buildings"] = "does not apply, because a plot has no building"
        if not view.has_own_property:
            reason = "does not apply to this home alone, because the association owns the land"
            left_out |= {"property": reason, "valuation": reason}
        parts: Json = {}
        for name in (
            "property",
            "buildings",
            "plans",
            "heritage",
            "water",
            "soil",
            "noise",
            "nature",
            "open_water",
            "valuation",
        ):
            part: PartView[BaseModel] | None = getattr(view, name)
            if name in left_out:
                parts[name] = left_out[name]
            elif part is None:
                parts[name] = "not checked"
            elif part.found is None:
                parts[name] = "the register has nothing about this place"
            else:
                parts[name] = part.found
        return tidy(parts)

    def distances(self) -> Json:
        """The way to the nearest shop, school, daycare, station, park and forest, and the trips.

        Minutes are for walking (`walk`) and by bike (`bike`). `km` is the way, not the straight line.
        """
        view = self._view
        places = {
            f"{self._fields[one.field].label}": one.model_dump(exclude={"field"}) for one in view.near
        } or "not calculated"
        answer: Json = {"nearest": places}
        if self._is_private_open:
            answer["trips"] = view.travel.trips if view.travel else "none, or not calculated"
        return tidy(answer)

    def similar_homes(self) -> Json:
        """Homes for sale that the price is compared with, and how far the price is above or below them."""
        view = self._view
        answer: Json = {}
        for key, neighbours in view.neighbours.items():
            answer[in_english(self._fields[key].label)] = {
                "difference_in_percent": view.values[key],
                "compared_with": view.comparisons[key].others if key in view.comparisons else 0,
                "homes_with_the_lowest_price_per_m2_first": [
                    one.model_dump(exclude={"id"}) for one in neighbours[:_MOST_NEIGHBOURS]
                ],
            }
        return tidy(answer)

    def household(self) -> Json:
        """What the household wants: budget, limits, wishes, the score of the home, assessments and notes."""
        if not self._is_private_open:
            raise Refused("The household keeps its budget, places, notes and assessments private.")
        view = self._view
        return wanted(self._search, self._fields) | tidy(
            {
                "limits_that_the_home_breaks": view.failures,
                "score_of_100": view.score,
                "assessments_newest_first": [
                    one.model_dump(include={"person", "text", "written"})
                    | {"rating_from_0_no_to_2_yes": one.rating}
                    for one in view.assessments
                ],
                "notes": view.notes,
            }
        )


def wanted(search: Search, fields: Mapping[str, Field]) -> Json:
    """The private part of a search."""
    return tidy(
        {
            "budget": search.budget,
            "limits": [
                {"about": fields[one.field].label}
                | one.model_dump(mode="json", exclude={"field", "if_unknown"})
                for one in search.must
            ],
            "wishes": [
                {"about": fields[one.field].label}
                | one.model_dump(mode="json", exclude={"field"}, exclude_none=True)
                for one in search.wishes
            ],
            "places": [place.name for place in search.travel.places],
        }
    )


def named_texts(home: Home) -> dict[str, str]:
    """The text of each listing, by its source."""
    texts: dict[str, str] = {}
    for listing, _, text in texts_of(home):
        name = listing.source if listing.source not in texts else f"{listing.source} ({len(texts) + 1})"
        texts[name] = text
    return texts


def document_texts(home: Home) -> dict[str, str]:
    """The quotes that a model found in each document, by the kind of the document."""
    texts: dict[str, str] = {}
    for document in home.current_documents:
        if document.reading:
            name = in_english(DOCUMENT_TYPES[document.kind].label)
            quotes = [one.quote for one in document.reading.findings]
            texts[name] = "\n\n".join([texts[name], *quotes] if name in texts else quotes)
    return texts


def _document(view: DocumentView) -> Json:
    if view.reading is None:
        return {"note": "Added, but no model has read it. So it is not checked."}
    return {
        "findings": [
            {
                "about": one.about,
                "quote": one.quote,
                "page": one.page,
                "grade": in_english(one.grade.label)
                if one.grade
                else "not clear"
                if view.has_grades
                else None,
                "seen_in_a_picture_so_less_certain": one.is_seen or bool(one.grade and one.grade.is_seen),
            }
            for one in view.reading.findings
        ],
        "pages_that_are_not_read": [page for some in view.reading.unread for page in some.pages],
        "pages_with_a_remark_that_we_could_not_prove": view.reading.unproven,
    }


def _amounts(parts: list[AmountView]) -> dict[str, float | str]:
    return {
        f"{in_english(part.label)} (estimate)" if part.is_estimate else in_english(part.label): "unknown"
        if part.amount is None
        else part.amount
        for part in parts
    }


def _yearly(lines: list[EstimateLineView]) -> dict[str, Json]:
    return {in_english(one.label): {"amount": one.yearly, "how": in_english(one.reason)} for one in lines}


def _parking(views: list[ParkingView]) -> list[Json]:
    """What a listing states and a model read about each garage and carport, in English words."""
    return [
        {
            "kind": one.kind,
            "area_in_m2": one.area,
            "stated_in_a_field_of_the_listing": one.is_stated,
            "facts_that_a_model_read": {
                in_english(fact.label): {
                    "says": fact.value,
                    "evidence": [
                        {
                            "quote": piece.quote,
                            "photo": piece.photo is not None,
                            "in_a_report": piece.finding is not None,
                        }
                        for piece in fact.evidence
                    ],
                }
                for fact in one.facts
            },
        }
        for one in views
    ]


def reason_in_english(one: Sentence, fields: Mapping[str, Field], reasons: Mapping[str, Sentence]) -> str:
    """The English words of why a value is unknown, for a model.

    A calculation that lacks other fields names them, with why each of them is unknown.
    """
    if one.key is not TextKey.REASON_NEEDS:
        return in_english(one)
    names: dict[str, list[str]] = {}
    for key in one.values:
        state = reason_in_english(reasons[key], fields, reasons)
        label = in_english(fields[key].label)
        names.setdefault(state, []).append(label[:1].lower() + label[1:])
    parts = "; ".join(f"{' and '.join(labels)}, {state}" for state, labels in names.items())
    return f"needs {parts}"


def _difference(one: float | None, other: float | None) -> float | None:
    return None if one is None or other is None else one - other


def _in_percent(view: BaseModel) -> Json:
    """Shares as the page shows them."""
    shares = ("change", "yearly", "market")
    found = view.model_dump(mode="json", exclude={"market_credit"})
    return {
        f"{key}_in_percent" if key in shares else key: value * 100 if key in shares and value else value
        for key, value in found.items()
    }


def tidy(data: object) -> Json:
    """Plain JSON, with numbers rounded as on the page."""
    plain = json.loads(json.dumps(data, default=_plain))
    rounded = _rounded(plain)
    assert isinstance(rounded, dict)
    return rounded


def _plain(value: object) -> object:
    if isinstance(value, Sentence):
        return in_english(value)
    return value.model_dump(mode="json") if isinstance(value, BaseModel) else str(value)


def _rounded(data: object) -> object:
    match data:
        case float():
            number = round(data) if abs(data) >= 1_000 else round(data, 2)
            return int(number) if number == int(number) else number
        case dict():
            return {key: _rounded(value) for key, value in data.items()}
        case list():
            return [_rounded(value) for value in data]
        case _:
            return data
