"""What the model can look up about the homes of one search."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal
from functools import cached_property

from pydantic import BaseModel, ConfigDict, StrictBool

from boligradar.app.assistant.home_tools import HomeTools, Refused, Shown, Tools, named_texts, tidy, wanted
from boligradar.app.home_page.home_desk import HomeDesk
from boligradar.extraction.answering import ECHO, SCORE
from boligradar.extraction.harness import Json
from boligradar.model import Home, Status, in_english, plain_number
from boligradar.search.evaluate import Match, Verdict, evaluate, is_considered, judge
from boligradar.search.fields import NOT_APPLICABLE, Answer, Field, NotApplicable, Subject, Value, fields_with
from boligradar.search.search import Limit, Op, Search, Sort, problems

_MOST_HOMES = 30
_MOST_FIELDS = 12
_MOST_TEXTS = 5  # The program of the model refuses a long answer of a tool.
_CHANGES_EACH_DAY = "days_on_market"


class HomeLimit(BaseModel):
    """One limit, such as {"field": "price", "op": "<=", "value": 4000000}. A category takes a list."""

    model_config = ConfigDict(extra="forbid")

    field: str
    op: Op
    value: StrictBool | float | list[str]


class SearchTools(Tools):
    """The search and the privacy are fixed, so no question can reach the homes of another search."""

    SCOPE = "It is about the homes of one search only."

    def __init__(self, desk: HomeDesk, search_id: int, *, is_private_open: bool) -> None:
        """Without `is_private_open`, only the regions and the home types of the search count."""
        search = desk.searches.get(search_id)
        if search is None:
            raise LookupError("There is no such search.")
        self._desk = desk
        self._is_private_open = is_private_open
        self._stored_id = search_id
        self._search_id = search_id if is_private_open else None
        self._search = (
            search
            if is_private_open
            else Search(name="Homes", regions=search.regions, home_types=search.home_types)
        )
        # The questions of the household say what it wishes.
        self.fields: Mapping[str, Field] = fields_with(
            desk.questions.all().values() if is_private_open else ()
        )

    def all(self) -> dict[str, Callable[..., Json | Shown]]:
        return {
            "find_homes": self.find_homes,
            "listing_texts": self.listing_texts,
            "home": self.home,
            "household": self.household,
        }

    @cached_property
    def _subjects(self) -> list[Subject]:
        """The homes for sale in the regions and of the types of the search."""
        for_sale = [home for home in self._desk.homes.all() if home.status is Status.FOR_SALE]
        subjects = self._desk.assessor.assess(for_sale, self._search, self._search_id)
        return [subject for subject in subjects if is_considered(self._search, subject)]

    def _matches(self, sort: Sort, *, hidden: bool = False) -> list[Match]:
        """The homes in the regions that are within the limits of the household, or outside them."""
        search = self._search.model_copy(update={"sort": sort})
        return evaluate(search, self._subjects, self.fields, hidden).matches

    def find_homes(
        self,
        fields: list[str],
        limits: Sequence[HomeLimit] = (),
        sort_by: str | None = None,
        descending: bool = False,
        most: int = 10,
        also_outside_the_limits_of_the_household: bool = False,
    ) -> Json:
        """Homes of this search that pass your `limits`, with the values of the `fields` that you name.

        `sort_by` is a field, or "score" for how well a home fits the wishes. Give it, because only the first
        `most` homes come back (30 at most). A home whose value is unknown does not pass a limit on it.
        `how_many_have_a_value` counts among all homes that you can find, so say it when only few have one.
        """
        chosen = [self._limit(one) for one in limits]
        sort = self._search.sort if sort_by is None else Sort(field=sort_by, descending=descending)
        used = list(dict.fromkeys([*fields, *(one.field for one in chosen)]))
        self._check(used, chosen, sort)
        reachable = self._matches(sort)
        within = len(reachable)
        if also_outside_the_limits_of_the_household:
            reachable = [*reachable, *self._matches(sort, hidden=True)]
        found = [match for match in reachable if self._passes(match.subject, chosen)]
        about = [*used, sort.field] if sort.field in self.fields and sort.field not in used else used
        values = {key: [self.fields[key].read(match.subject) for match in reachable] for key in about}
        return tidy(
            {
                "homes_in_the_regions": within + len(self._matches(sort, hidden=True)),
                "within_the_limits_of_the_household": within,
                "pass_your_limits": len(found),
                ECHO: [one.model_dump(mode="json") for one in limits],
                "how_many_have_a_value": {key: _count(column) for key, column in values.items()},
                "remarks": [
                    remark for key, column in values.items() if (remark := self._few(key, column, reachable))
                ],
                "homes": [self._row(match, about) for match in found[: max(1, min(most, _MOST_HOMES))]],
            }
        )

    def listing_texts(self, homes: list[int]) -> Json:
        """What the estate agents write about these homes, usually in Danish. At most 5 homes at once."""
        if len(homes) > _MOST_TEXTS:
            raise Refused(f"Ask for the texts of at most {_MOST_TEXTS} homes at once.")
        found = [self._home(one) for one in homes]
        return {"homes": [_head(home) | {"texts": {**named_texts(home)}} for home in found]}

    def home(self, home: int) -> Json:
        """Everything that is known about one home: all fields, warnings, price history, earlier sales."""
        found = self._home(home)
        tools = HomeTools(self._desk, found.id, self._stored_id, is_private_open=self._is_private_open)
        return {"homes": [_head(found) | tools.home()]}

    def household(self) -> Json:
        """What the household wants: budget, limits and wishes."""
        if not self._is_private_open:
            raise Refused("The household keeps its budget, places, notes and assessments private.")
        return wanted(self._search, self.fields)

    def counts(self) -> Json:
        """How many homes the search has, for a question about all searches."""
        within = len(self._matches(self._search.sort))
        return {
            "homes_in_the_regions": within + len(self._matches(self._search.sort, hidden=True)),
            "within_the_limits_of_the_household": within,
        }

    @cached_property
    def calculated_keys(self) -> frozenset[str]:
        """The fields that this search calculates, such as costs and trips. Another search can differ."""
        return frozenset[str]().union(*(subject.calculated for subject in self._subjects))

    @property
    def home_ids(self) -> set[int]:
        """The homes for sale in the regions and of the types of the search."""
        return {subject.home.id for subject in self._subjects}

    def _stable(self, answer: Json) -> object:
        return stable_homes(answer, self.fields)

    def _home(self, home_id: int) -> Home:
        for subject in self._subjects:
            if subject.home.id == home_id:
                return subject.home
        raise Refused(f"No home of this search has the id {home_id}. Use the ids that `find_homes` gives.")

    def _limit(self, one: HomeLimit) -> Limit:
        value = one.value if isinstance(one.value, bool) else _exact(one.value)
        return Limit.model_validate({"field": one.field, "op": one.op, "value": value})

    def _check(self, used: list[str], limits: list[Limit], sort: Sort) -> None:
        if len(used) > _MOST_FIELDS:
            raise Refused(f"Name at most {_MOST_FIELDS} fields.")
        if unknown := [key for key in used if key not in self.fields]:
            raise Refused(f"There is no field {', '.join(unknown)}.")
        search = Search(name="Question", must=tuple(limits), sort=sort)
        if found := problems(search, self.fields):
            raise Refused("; ".join(found))

    def _passes(self, subject: Subject, limits: list[Limit]) -> bool:
        return all(
            judge(limit, self.fields[limit.field].read(subject), subject) is Verdict.PASSES
            for limit in limits
        )

    def _few(self, key: str, values: list[Answer], matches: list[Match]) -> str | None:
        """What the page says beside the answer when the texts of the listings do not state a fact for all."""
        field = self.fields[key]
        able = [
            (value, match.subject)
            for value, match in zip(values, matches, strict=True)
            if value is not NOT_APPLICABLE
        ]
        known = sum(value is not None for value, _ in able)
        if not field.is_fact or field.register or known == len(able):
            return None
        read = sum(
            subject.home.is_read_for(key, is_own=field.is_own, in_text=field.is_in_text)
            for _, subject in able
        )
        work = "read the texts" if field.is_in_text else "looked at the photos"
        return (
            f"{in_english(field.label)}: known for {known} of {len(able)} homes. "
            f"The model has {work} of {read}."
        )

    def _row(self, match: Match, keys: list[str]) -> Json:
        values, unknown = {}, []
        for key in keys:
            value = self.fields[key].read(match.subject)
            if value is None:
                unknown.append(key)
            else:
                values[key] = _plain(value)
        row = _head(match.subject.home) | {"values": values, "unknown": unknown}
        if match.score and match.score.value is not None:
            row[SCORE] = round(match.score.value * 100)  # as the page shows it
        return row


def stable_homes(answer: Json, fields: Mapping[str, Field]) -> object:
    """Another home in the search changes the counts, but not what an answer says about its homes."""
    homes = answer.get("homes")
    if not isinstance(homes, list):
        return answer
    for one in homes:
        for values in (one, one.get("values", {}), one.get("known", {})):
            values.pop(_CHANGES_EACH_DAY, None)
            values.pop(f"{in_english(fields[_CHANGES_EACH_DAY].label)} (days)", None)
            values.pop("since_the_last_sale", None)
    return homes


def _head(home: Home) -> Json:
    address = home.address
    return {
        "id": home.id,
        "address": f"{address.street}, {address.postcode} {address.city}",
        "type": home.home_type,
    }


def _count(values: list[Answer]) -> str:
    able = [one for one in values if one is not NOT_APPLICABLE]
    unknown = able.count(None)
    return f"{len(able) - unknown} of {len(able)}, unknown for {unknown}"


def _plain(value: Value | NotApplicable) -> float | str | bool:
    if isinstance(value, NotApplicable):
        return "does not apply"
    return plain_number(value) if isinstance(value, Decimal) else value


def _exact(value: float | list[str]) -> str | list[str]:
    """A decimal text keeps 0.1 as it is."""
    return value if isinstance(value, list) else str(value)
