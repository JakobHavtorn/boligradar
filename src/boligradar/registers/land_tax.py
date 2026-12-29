"""The land tax rate of each municipality, from the open table EJDSK2 of Danmarks Statistik."""

from __future__ import annotations

from decimal import Decimal
from functools import lru_cache

from boligradar.registers.base import Unavailable
from boligradar.registers.statbank import StatBankTable

_LAND_TAX = "1"  # grundskyldspromille. The other rates of the table are for businesses and public property.


class LandTaxRates:
    credit = "Grundskyldspromille: Danmarks Statistik, EJDSK2"

    def __init__(self, table: StatBankTable | None = None) -> None:
        self._table = table or StatBankTable("EJDSK2")
        self._rate = lru_cache(maxsize=None)(self._read)  # Many homes share a municipality.

    def rate(self, municipality: str, year: int) -> Decimal | Unavailable:
        """In per mille."""
        answer = self._rate(municipality, year)
        if isinstance(answer, Unavailable):
            self._rate.cache_clear()
        return answer

    def _read(self, municipality: str, year: int) -> Decimal | Unavailable:
        found = self._table.read(OMRÅDE=municipality, SKATPRO=_LAND_TAX, Tid=str(year))
        if isinstance(found, Unavailable):
            return found
        rate = found.get((municipality, _LAND_TAX, str(year)))
        return rate or Unavailable(f"Danmarks Statistik has no land tax rate for {year} here.")
