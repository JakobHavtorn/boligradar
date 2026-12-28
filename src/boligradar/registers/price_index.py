"""How prices of homes moved in each part of the country, from the open table EJ56 of Danmarks Statistik."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from functools import lru_cache

from boligradar.model import PriceIndex, Site
from boligradar.registers.base import Answer, Found, NotFound, Unavailable
from boligradar.registers.statbank import StatBankTable

# Detached and terraced houses together, all apartments, and holiday homes.
_HOUSES, _APARTMENTS, _HOLIDAY_HOMES = "0111", "2103", "0801"
_INDEX = "100"  # the other numbers of the table are changes in percent

# The municipalities of each part of the country (landsdel). Danmarks Statistik, read on 28 December 2026:
# https://www.dst.dk/da/Statistik/dokumentation/nomenklaturer/nuts
_PARTS = {
    "01": "101 147 155 185",  # Byen København
    "02": "151 153 157 159 161 163 165 167 169 173 175 183 187",  # Københavns omegn
    "03": "190 201 210 217 219 223 230 240 250 260 270",  # Nordsjælland
    "04": "400 411",  # Bornholm
    "05": "253 259 265 269 350",  # Østsjælland
    "06": "306 316 320 326 329 330 336 340 360 370 376 390",  # Vest- og Sydsjælland
    "07": "410 420 430 440 450 461 479 480 482 492",  # Fyn
    "08": "510 530 540 550 561 563 573 575 580 607 621 630",  # Sydjylland
    "09": "615 706 707 710 727 730 740 741 746 751 766",  # Østjylland
    "10": "657 661 665 671 756 760 779 791",  # Vestjylland
    "11": "773 787 810 813 820 825 840 846 849 851 860",  # Nordjylland
}
_PART_OF = {code: part for part, codes in _PARTS.items() for code in codes.split()}


class PriceIndexRegister:
    name = "Danmarks Statistik"
    credit = "Prisindeks: Danmarks Statistik, EJ56"

    def __init__(self, table: StatBankTable | None = None) -> None:
        self._table = table or StatBankTable("EJ56")
        self._index = lru_cache(maxsize=len(_PARTS))(self._read)

    def lookup(self, questions: Sequence[Site]) -> list[Answer[PriceIndex]]:
        parts = [_PART_OF.get(site.municipality) for site in questions]
        return [self._index_of(part) if part else NotFound() for part in parts]

    def _index_of(self, part: str) -> Answer[PriceIndex]:
        """All homes in a part of the country share its numbers for a day."""
        answer = self._index(part, date.today())
        if isinstance(answer, Unavailable):
            self._index.cache_clear()
        return answer

    def _read(self, part: str, _: date) -> Answer[PriceIndex]:
        kinds = ",".join((_HOUSES, _APARTMENTS, _HOLIDAY_HOMES))
        found = self._table.read(OMRÅDE=part, EJENDOMSKATE=kinds, TAL=_INDEX, Tid="*")
        if isinstance(found, Unavailable):
            return found

        def of(kind: str) -> dict[str, Decimal]:
            return {quarter: number for (_, one, _, quarter), number in found.items() if one == kind}

        return Found(
            PriceIndex(houses=of(_HOUSES), apartments=of(_APARTMENTS), holiday_homes=of(_HOLIDAY_HOMES))
        )
