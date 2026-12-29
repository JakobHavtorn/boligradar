"""The land tax rate of each municipality, from the open table EJDSK2 of Danmarks Statistik.

https://www.statistikbanken.dk/EJDSK2
"""

from __future__ import annotations

import csv
from decimal import Decimal, InvalidOperation
from functools import lru_cache

from boligradar.registers.base import Unavailable
from boligradar.registers.courier import Courier

_TABLE = "https://api.statbank.dk/v1/data/EJDSK2/CSV"
_LAND_TAX = "1"  # grundskyldspromille. The other rates of the table are for businesses and public property.


class LandTaxRates:
    credit = "Grundskyldspromille: Danmarks Statistik, EJDSK2"

    def __init__(self, table: Courier | None = None) -> None:
        self._table = table or Courier("Danmarks Statistik", _TABLE)
        self._rate = lru_cache(maxsize=None)(self._read)  # Many homes share a municipality.

    def rate(self, municipality: str, year: int) -> Decimal | Unavailable:
        """In per mille."""
        answer = self._rate(municipality, year)
        if isinstance(answer, Unavailable):
            self._rate.cache_clear()
        return answer

    def _read(self, municipality: str, year: int) -> Decimal | Unavailable:
        reply = self._table.ask(
            {
                "lang": "en",
                "valuePresentation": "Code",
                "OMRÅDE": municipality,
                "SKATPRO": _LAND_TAX,
                "Tid": str(year),
            }
        )
        if isinstance(reply, Unavailable):
            return reply
        try:
            [_, [*found, rate]] = csv.reader(reply.text.lstrip("\ufeff").splitlines(), delimiter=";")
            number = Decimal(rate.replace(",", "."))
        except (ValueError, InvalidOperation):
            return self._table.unreadable
        return (
            number if found == [municipality, _LAND_TAX, str(year)] and number > 0 else self._table.unreadable
        )
