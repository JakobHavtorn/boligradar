"""An invented Datafordeler, which answers from tables."""

import json
import os
import re
from pathlib import Path

import httpx2
import pytest

from boligradar.registers.datafordeler import Datafordeler

KEY = "invented-key"
LIVE_KEY_FILE = "BOLIGRADAR_LIVE_REGISTER_KEY_FILE"
needs_live_key = pytest.mark.skipif(
    LIVE_KEY_FILE not in os.environ, reason=f"set {LIVE_KEY_FILE} to call the real service"
)


def live_service():
    key = Path(os.environ[LIVE_KEY_FILE]).expanduser().read_text().strip()
    return Datafordeler(lambda: key)


class FakeDatafordeler:
    """Give each table as a list of rows, by the name of the entity. `replies` come before the tables."""

    def __init__(self, tables=None, replies=(), key=KEY):
        self.tables = tables or {}
        self.replies = list(replies)
        self.key = key
        self.time = 0.0
        self.requests = []
        self.questions = []
        self.pauses: list[float] = []
        self.sent: list[httpx2.Response] = []
        self.service = Datafordeler(
            lambda: self.key, httpx2.MockTransport(self._reply), self.pauses.append, lambda: self.time
        )

    def asked(self, entity):
        return [question for question in self.questions if question.startswith(f"{{{entity}(")]

    def _reply(self, request):
        reply = self._answer(request)
        self.sent.append(reply)
        return reply

    def _answer(self, request):
        self.requests.append(request)
        question = json.loads(request.content)["query"]
        self.questions.append(question)
        if self.replies:
            reply = self.replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return reply
        [entity] = re.findall(r"^{(\w+)\(", question)
        rows = self.tables.get(entity, [])
        if among := re.search(r"where: {(\w+): {in: (\[.*?\])}}", question):
            rows = [row for row in rows if row[among[1]] in json.loads(among[2])]
        return page(entity, rows)


def page(entity, rows, after=None):
    info = {"hasNextPage": after is not None, "endCursor": after}
    return httpx2.Response(200, json={"data": {entity: {"nodes": rows, "pageInfo": info}}})
