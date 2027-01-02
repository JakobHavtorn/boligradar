"""What a question can be about: one home, or all homes of a search."""

from __future__ import annotations

import time
from collections.abc import Sequence
from functools import partial
from pathlib import Path

from boligradar.app.assistant.all_search_tools import AllSearchTools
from boligradar.app.assistant.home_tools import HomeTools, Tools, document_texts, named_texts
from boligradar.app.assistant.question_desk import Topic
from boligradar.app.assistant.search_tools import SearchTools
from boligradar.app.assistant.tool_server import command_for
from boligradar.app.home_page.home_desk import HomeDesk
from boligradar.app.storage.exchange_store import About, LookUp
from boligradar.extraction.answering import all_searches_question_about, homes_question_about, question_about
from boligradar.facts import text_facts
from boligradar.model import Home, in_english
from boligradar.search.fields import explain

_REMEMBERS = 5  # seconds


def tools_about(desk: HomeDesk, about: About, *, is_private_open: bool) -> Tools:
    """Raises LookupError when the home or the search is gone."""
    if about.search_id is None:
        return AllSearchTools(desk, is_private_open=is_private_open)
    if about.home_id is None:
        return SearchTools(desk, about.search_id, is_private_open=is_private_open)
    return HomeTools(desk, about.home_id, about.search_id, is_private_open=is_private_open)


class Topics:
    def __init__(self, desk: HomeDesk, folder: Path, *, is_demo: bool = False) -> None:
        self._desk = desk
        self._folder = folder  # with the database, for the program that gives the tools
        self._is_demo = is_demo
        self._known: dict[str, str] = {}
        self._homes: list[Home] = []  # those that `_known` rests on. A change gives another list.
        self._since = 0.0

    def of(self, about: About, is_private_open: bool) -> Topic:
        """Raises LookupError when the home or the search is gone."""
        tools = tools_about(self._desk, about, is_private_open=is_private_open)
        server = command_for(
            self._folder, about, tuple(tools.all()), is_private_open=is_private_open, is_demo=self._is_demo
        )
        if isinstance(tools, SearchTools | AllSearchTools):
            described = "\n".join(map(explain, tools.fields.values()))
            notes = " ".join(in_english(field.note) for field in tools.fields.values())
            ask = all_searches_question_about if isinstance(tools, AllSearchTools) else homes_question_about
            return Topic(partial(ask, tools=server, fields=described), notes=notes)
        home = self._desk.homes.get(about.home_id or 0)
        assert home
        facts = text_facts(home.home_type, self._desk.questions.facts())
        if not is_private_open:  # The questions of the household say what it wishes.
            facts = {key: fact for key, fact in facts.items() if not fact.is_own}
        return Topic(
            partial(question_about, tools=server, facts=facts),
            named_texts(home) | document_texts(home),
            facts,
            photos=tools.pictures if isinstance(tools, HomeTools) else (),
        )

    def fingerprint(self, about: About, is_private_open: bool, look_ups: Sequence[LookUp]) -> str:
        """Changes when what the model looked up changes.

        The page asks often while a model answers, so this remembers its answers for a moment.
        """
        homes, at = self._desk.homes.all(), time.monotonic()
        if homes is not self._homes or at - self._since > _REMEMBERS:
            self._homes, self._since, self._known = homes, at, {}
        key = repr((about, is_private_open, look_ups))
        if key not in self._known:
            tools = tools_about(self._desk, about, is_private_open=is_private_open)
            self._known[key] = tools.fingerprint(look_ups)
        return self._known[key]
