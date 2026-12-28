"""Estimates the owner cost (ejerudgift) of a house: its property taxes, and other fixed costs.

A buyer pays the full taxes. An owner from before 2024 can have a discount that ends when they sell.
"""

from __future__ import annotations

from decimal import Decimal
from typing import NamedTuple

from boligradar.costs.maintenance import Line, danish
from boligradar.costs.remark import Remark
from boligradar.model import Frozen, Home, Valuation

# The rates of the property tax act (ejendomsskatteloven) for 2026 and 2027, from Skatteministeriet, page of
# 27 August 2026. The two shares are §§ 13, 14 and 17, and the rates and the limit are § 22:
# https://svmn.dk/tal-og-metode/satser/satser-og-beloebsgraenser-i-lovgivningen/ejendomsskatteloven
TAXED_SHARE = Decimal("0.8")  # of the property value, and of the land value
VALUE_TAX = Decimal("5.1")  # per mille
VALUE_TAX_ABOVE_LIMIT = Decimal(14)  # per mille
VALUE_LIMIT = Decimal(9_007_000)  # kr. of the taxed share

# How far the stated owner cost and our estimate can be from each other before the page says so.
_FAR_SHARE, _FAR_AMOUNT = Decimal("0.25"), Decimal(1_000)


class FixedCosts(Frozen):
    """The parts of the owner cost of a house beside the taxes, in kr. per year. The settings explain them."""

    insurance: Decimal = Decimal(6_900)
    other: Decimal = Decimal(6_000)


class OwnerCost(NamedTuple):
    """An estimate, never what a listing states."""

    lines: list[Line]
    yearly: Decimal | None  # None when we know too little. It is never zero for that reason.

    @property
    def monthly(self) -> Decimal | None:
        return None if self.yearly is None else self.yearly / 12


def estimate_owner_cost(home: Home, costs: FixedCosts) -> OwnerCost:
    """Nothing for a home in a shared building, because we do not know the fee of its association.

    Nothing either for a house on the land of another, because we do not know the rent of the land.
    """
    answer = home.surroundings.valuation
    valuation = answer.found if answer else None
    is_known = valuation and valuation.has_own_land and not valuation.is_from_old_system
    if valuation is None or not is_known or home.home_type.is_shared:
        return OwnerCost([], None)
    if not home.home_type.has_building:
        land_tax = _land_tax(valuation)
        return OwnerCost([land_tax], land_tax.yearly)
    lines = [
        _value_tax(valuation),
        _land_tax(valuation),
        Line("House insurance", costs.insurance, "A typical price, from the settings"),
        Line("Refuse and other fixed costs", costs.other, "A typical amount, from the settings"),
    ]
    return OwnerCost(lines, sum((line.yearly for line in lines), Decimal(0)))


def _value_tax(valuation: Valuation) -> Line:
    taxed = valuation.property_value * TAXED_SHARE
    above = max(taxed - VALUE_LIMIT, Decimal(0))
    amount = ((taxed - above) * VALUE_TAX + above * VALUE_TAX_ABOVE_LIMIT) / 1000
    value = danish(valuation.property_value)
    reason = f"{danish(VALUE_TAX)} per mille of 80% of the property value of {value} kr."
    if above:
        reason += f" {danish(VALUE_TAX_ABOVE_LIMIT)} per mille of the part above {danish(VALUE_LIMIT)} kr."
    return Line("Property value tax (ejendomsværdiskat)", amount, reason)


def _land_tax(valuation: Valuation) -> Line:
    rate = valuation.land_tax_rate
    amount = valuation.land_value * TAXED_SHARE * rate / 1000
    reason = (
        f"{danish(rate)} per mille of 80% of the land value of {danish(valuation.land_value)} kr. "
        f"That is the rate of the municipality for {valuation.tax_year}."
    )
    return Line("Land tax (grundskyld)", amount, reason)


def owner_cost_remarks(home: Home, estimate: OwnerCost) -> list[Remark]:
    """A remark when the listing and our estimate are far from each other."""
    stated, expected = home.fields.owner_cost, estimate.monthly
    if stated is None or expected is None:
        return []
    gap = stated - expected
    if abs(gap) < max(_FAR_AMOUNT, expected * _FAR_SHARE):
        return []
    amount = f"{danish(Decimal(round(abs(gap) / 100) * 100))} kr. a month"
    if gap < 0:
        text = (
            f"The listing states about {amount} less than our estimate. The owner can have a tax discount "
            "that ends with the sale. Ask the agent whether the taxes are those of a new owner."
        )
    else:
        text = (
            f"The listing states about {amount} more than our estimate. "
            "There can be a fee to an association of owners, or a loan in it. Ask the agent."
        )
    return [Remark("Owner cost (ejerudgift) beside our estimate", text, is_known=True)]
