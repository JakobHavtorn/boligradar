"""The comparable monthly cost of living in a home."""

from __future__ import annotations

from decimal import Decimal
from typing import NamedTuple


class Part(NamedTuple):
    label: str
    amount: Decimal | None  # None when we do not know it for this home
    needs: str  # the search field without which the amount is unknown
    is_estimate: bool = False


class MonthlyCost(NamedTuple):
    parts: list[Part]

    @property
    def known(self) -> Decimal:
        """The sum of the known parts. The real cost is at least this."""
        return sum((part.amount for part in self.parts if part.amount is not None), Decimal(0))

    @property
    def missing(self) -> list[str]:
        return [part.label for part in self.parts if part.amount is None]

    @property
    def total(self) -> Decimal | None:
        """None when a part is unknown, because a sum without it would look too cheap."""
        return None if self.missing else self.known


def monthly_cost(
    payment: Decimal | None,
    owner_cost: Decimal | None,
    maintenance: Decimal | None,
    heating: Decimal | None,
    *,
    is_owner_cost_stated: bool = True,
    counts_heating: bool = True,
) -> MonthlyCost:
    parts = [
        Part("Loan after tax", payment, needs="price", is_estimate=True),
        Part("Owner cost (ejerudgift)", owner_cost, needs="owner_cost", is_estimate=not is_owner_cost_stated),
        Part("Maintenance", maintenance, needs="living_area", is_estimate=True),
    ]
    if counts_heating:
        parts.append(Part("Heating", heating, needs="heating_cost", is_estimate=True))
    return MonthlyCost(parts)
