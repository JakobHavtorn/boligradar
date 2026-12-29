"""The public valuation of a home, from Ejendomsvurdering (VUR) on Datafordeler.

The register has final valuations only. The codes are explained at
https://confluence.kds.dk/pages/viewpage.action?pageId=82346523
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date
from decimal import Decimal
from functools import partial
from typing import Any

from boligradar.model import Site, Valuation
from boligradar.registers.base import Answer, Unavailable
from boligradar.registers.cadastre import find_property
from boligradar.registers.datafordeler import Datafordeler, NoAnswer
from boligradar.registers.land_tax import LandTaxRates

# The code VURMark tells where a valuation comes from. These are from the system that ended in 2020.
# No tax comes from them any longer.
_OLD_SYSTEM = {1, 4, 15}
_INDEXED = {30, 31, 32}  # an older valuation that was moved to the prices of a later year


class ValuationRegister:
    name = "Ejendomsvurdering"
    credit = f"Vurdering: Vurderingsstyrelsen, CC BY 4.0. {LandTaxRates.credit}"

    def __init__(
        self,
        service: Datafordeler,
        rates: LandTaxRates | None = None,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._service = service
        self._rates = rates or LandTaxRates()
        self._today = today

    def lookup(self, questions: Sequence[Site]) -> list[Answer[Valuation]]:
        return [self._service.answer(partial(self._find, site)) for site in questions]

    def _find(self, site: Site) -> Valuation | None:
        """None when the home has no property number of its own, or no valuation. Raises `NoAnswer`."""
        home = find_property(self._service, site)
        if home is None or home.number is None:
            return None
        newest = self._newest(home.number)
        if newest is None:
            return None
        year = self._today().year
        rate = self._rates.rate(site.municipality, year)
        if isinstance(rate, Unavailable):
            raise NoAnswer(rate.reason)
        mark = newest["VURMark"]
        return Valuation(
            year=newest["aar"],
            property_value=Decimal(newest["ejendomvaerdiBeloeb"]),
            land_value=Decimal(newest["grundvaerdiBeloeb"]),
            is_from_old_system=mark in _OLD_SYSTEM,
            is_indexed=mark in _INDEXED,
            has_own_land=home.has_own_land,
            land_tax_rate=rate,
            tax_year=year,
        )

    def _newest(self, number: int) -> dict[str, Any] | None:
        links = self._service.find("VUR_BFEKrydsreference", "fkEjendomsvurderingID", BFEnummer=[number])
        found = self._service.find(
            "VUR_Ejendomsvurdering",
            "id aar aendringDato ejendomvaerdiBeloeb grundvaerdiBeloeb VURMark",
            id=[one["fkEjendomsvurderingID"] for one in links],
        )
        # In 2020 both systems valued a home. The new one counts, although the old one has a later date.
        return max(
            found,
            key=lambda one: (one["VURMark"] not in _OLD_SYSTEM, one["aar"], one["aendringDato"], one["id"]),
            default=None,
        )
