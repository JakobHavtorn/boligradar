"""The comparable monthly cost of living in a home."""

from __future__ import annotations

from decimal import Decimal
from typing import NamedTuple

from boligradar.model import HomeType

NO_HOUSE = "the plot has no house yet"


class Part(NamedTuple):
    label: str
    amount: Decimal | None  # None when we do not know it for this home
    needs: str  # the search field without which the amount is unknown
    is_estimate: bool = False
    why_unknown: str = ""  # when no field explains it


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
    home_type: HomeType,
    payment: Decimal | None,
    owner_cost: Decimal | None,
    maintenance: Decimal | None,
    heating: Decimal | None,
    *,
    is_owner_cost_stated: bool = True,
    counts_heating: bool = True,
) -> MonthlyCost:
    """A part that a home of this type cannot have is left out.

    A plot has a part that nobody knows, the house to build. Without it a plot would look cheaper than a home.
    """
    is_cooperative = home_type is HomeType.COOPERATIVE_HOME
    fixed = "Fee to the association (boligydelse)" if is_cooperative else "Owner cost (ejerudgift)"
    parts = [
        Part("Loan after tax", payment, needs="price", is_estimate=True),
        Part(fixed, owner_cost, needs="owner_cost", is_estimate=not is_owner_cost_stated),
    ]
    if not home_type.has_building:
        parts.append(Part("The house to build", None, needs="", why_unknown=NO_HOUSE))
        return MonthlyCost(parts)
    parts.append(Part("Maintenance", maintenance, needs="living_area", is_estimate=True))
    if counts_heating:
        parts.append(Part("Heating", heating, needs="heating_cost", is_estimate=True))
    return MonthlyCost(parts)
