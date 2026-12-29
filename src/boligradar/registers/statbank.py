"""Reads one table of Danmarks Statistik, which is open and needs no key: https://www.statistikbanken.dk"""

from __future__ import annotations

import csv
from decimal import Decimal, InvalidOperation

from boligradar.registers.base import Unavailable
from boligradar.registers.courier import Courier


class StatBankTable:
    def __init__(self, table: str, courier: Courier | None = None) -> None:
        url = f"https://api.statbank.dk/v1/data/{table}/CSV"
        self._courier = courier or Courier("Danmarks Statistik", url)

    def read(self, **chosen: str) -> dict[tuple[str, ...], Decimal] | Unavailable:
        """The numbers for the chosen codes, by those codes in the order of the table.

        `*` chooses all codes. A number that the table does not have is left out.
        """
        reply = self._courier.ask({"lang": "en", "valuePresentation": "Code", **chosen})
        if isinstance(reply, Unavailable):
            return reply
        found = {}
        try:
            [head, *rows] = csv.reader(reply.text.lstrip("\ufeff").splitlines(), delimiter=";")
            if head[-1] != "INDHOLD":
                return self._courier.unreadable
            for *codes, number in rows:
                if len(codes) != len(head) - 1:
                    return self._courier.unreadable
                if number != "..":
                    found[tuple(codes)] = Decimal(number.replace(",", "."))
        except (ValueError, InvalidOperation):
            return self._courier.unreadable
        return found
