"""What the model can look up about the homes of all searches."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from functools import cached_property

from boligradar.app.assistant.home_tools import Refused, Shown, Tools
from boligradar.app.assistant.search_tools import HomeLimit, SearchTools, stable_homes
from boligradar.app.home_page.home_desk import HomeDesk
from boligradar.extraction.answering import OF_THE_SEARCH, SCORE, SEARCH
from boligradar.extraction.harness import Json
from boligradar.search.fields import Field, fields_with


class AllSearchTools(Tools):
    """Each tool but `searches` looks in one search, so a number of a search always comes with its name.

    The privacy is fixed, and counts for all searches.
    """

    SCOPE = "It is about the homes of all searches. Each tool but `searches` takes the search to look in."

    def __init__(self, desk: HomeDesk, *, is_private_open: bool) -> None:
        self._desk = desk
        self._is_private_open = is_private_open
        # The questions of the household say what it wishes. They are the same in all searches.
        self.fields: Mapping[str, Field] = fields_with(
            desk.questions.all().values() if is_private_open else ()
        )

    def all(self) -> dict[str, Callable[..., Json | Shown]]:
        return {
            "searches": self.searches,
            "find_homes": self.find_homes,
            "listing_texts": self.listing_texts,
            "home": self.home,
            "household": self.household,
        }

    @cached_property
    def _each(self) -> dict[int, tuple[str, SearchTools]]:
        """The name and the tools of each search, by its id."""
        return {
            key: (search.name, SearchTools(self._desk, key, is_private_open=self._is_private_open))
            for key, search in self._desk.searches.all().items()
        }

    def searches(self) -> Json:
        """The searches of the household with their ids, names and the number of their homes. Call it first.

        A home can be in several searches, so `homes_in_all_searches` counts each home once.
        """
        homes = set[int]().union(*(tools.home_ids for _, tools in self._each.values()))
        return {
            "searches": [
                {"id": key, "name": name} | tools.counts() for key, (name, tools) in self._each.items()
            ],
            "homes_in_all_searches": len(homes),
        }

    def find_homes(
        self,
        search: int,
        fields: list[str],
        limits: Sequence[HomeLimit] = (),
        sort_by: str | None = None,
        descending: bool = False,
        most: int = 10,
        also_outside_the_limits_of_the_household: bool = False,
    ) -> Json:
        """Homes of the search with the id `search` that pass your `limits`, with the values of the `fields`.

        `sort_by` is a field, or "score" for how well a home fits the wishes of that search. Give it, because
        only the first `most` homes come back (30 at most). A home whose value is unknown does not pass a
        limit on it. `also_in_searches` names the other searches that have the home, where its numbers can
        differ.
        """
        answer = self._tools(search).find_homes(
            fields, limits, sort_by, descending, most, also_outside_the_limits_of_the_household
        )
        return self._marked(search, answer)

    def listing_texts(self, search: int, homes: list[int]) -> Json:
        """What the estate agents write about these homes of the search, usually in Danish. At most 5."""
        return self._marked(search, self._tools(search).listing_texts(homes))

    def home(self, search: int, home: int) -> Json:
        """Everything that is known about one home, as the search with the id `search` sees it."""
        return self._marked(search, self._tools(search).home(home))

    def household(self, search: int) -> Json:
        """What the household wants in the search with the id `search`: budget, limits and wishes."""
        wanted = self._tools(search).household()
        return {SEARCH: self._named(search)} | wanted

    def _tools(self, search: int) -> SearchTools:
        if search not in self._each:
            raise Refused(f"There is no search with the id {search}. Use the ids that `searches` gives.")
        return self._each[search][1]

    def _named(self, search: int) -> Json:
        return {"id": search, "name": self._each[search][0]}

    def _marked(self, search: int, answer: Json) -> Json:
        """Each home with the search that the answer comes from, and the other searches that have it.

        It marks the values that the search calculates, and the score, because another search can differ.
        """
        calculated = self._tools(search).calculated_keys
        for home in answer.get("homes", []):
            home[SEARCH] = self._named(search)
            keys = [key for key in home.get("values", {}) if key in calculated] + [SCORE] * (SCORE in home)
            if keys:
                home[OF_THE_SEARCH] = keys
            others = [
                name
                for key, (name, tools) in self._each.items()
                if key != search and home["id"] in tools.home_ids
            ]
            if others:
                home["also_in_searches"] = others
        return answer

    def _stable(self, answer: Json) -> object:
        if "searches" in answer:  # A new home changes the counts, but not which searches there are.
            return [(one["id"], one["name"]) for one in answer["searches"]]
        return stable_homes(answer, self.fields)
