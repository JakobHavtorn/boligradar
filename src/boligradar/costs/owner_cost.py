"""Estimates the owner cost (ejerudgift) of a house: its property taxes, and other fixed costs.

A buyer pays the full taxes. An owner from before 2024 can have a discount that ends when they sell.
"""

from __future__ import annotations

from decimal import Decimal
from typing import NamedTuple

from boligradar.costs.maintenance import Line
from boligradar.costs.remark import Remark
from boligradar.model import Frozen, Home, TextKey, Valuation, danish, sentence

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
        Line(
            sentence(TextKey.LINE_INSURANCE),
            costs.insurance,
            sentence(TextKey.LINE_INSURANCE_REASON),
        ),
        Line(
            sentence(TextKey.LINE_OTHER_FIXED),
            costs.other,
            sentence(TextKey.LINE_OTHER_FIXED_REASON),
        ),
    ]
    return OwnerCost(lines, sum((line.yearly for line in lines), Decimal(0)))


def _value_tax(valuation: Valuation) -> Line:
    taxed = valuation.property_value * TAXED_SHARE
    above = max(taxed - VALUE_LIMIT, Decimal(0))
    amount = ((taxed - above) * VALUE_TAX + above * VALUE_TAX_ABOVE_LIMIT) / 1000
    value = danish(valuation.property_value)
    if above:
        reason = sentence(
            TextKey.LINE_VALUE_TAX_ABOVE,
            danish(VALUE_TAX),
            value,
            danish(VALUE_TAX_ABOVE_LIMIT),
            danish(VALUE_LIMIT),
        )
    else:
        reason = sentence(TextKey.LINE_VALUE_TAX_REASON, danish(VALUE_TAX), value)
    return Line(sentence(TextKey.LINE_VALUE_TAX), amount, reason)


def _land_tax(valuation: Valuation) -> Line:
    rate = valuation.land_tax_rate
    amount = valuation.land_value * TAXED_SHARE * rate / 1000
    return Line(
        sentence(TextKey.LINE_LAND_TAX),
        amount,
        sentence(
            TextKey.LINE_LAND_TAX_REASON,
            danish(rate),
            danish(valuation.land_value),
            str(valuation.tax_year),
        ),
    )


def owner_cost_remarks(home: Home, estimate: OwnerCost) -> list[Remark]:
    """A remark when the listing and our estimate are far from each other."""
    stated, expected = home.fields.owner_cost, estimate.monthly
    if stated is None or expected is None:
        return []
    gap = stated - expected
    if abs(gap) < max(_FAR_AMOUNT, expected * _FAR_SHARE):
        return []
    amount = danish(Decimal(round(abs(gap) / 100) * 100))
    key = TextKey.REMARK_GAP_LESS if gap < 0 else TextKey.REMARK_GAP_MORE
    return [Remark(sentence(TextKey.REMARK_OWNER_COST_BESIDE), sentence(key, amount), is_known=True)]
