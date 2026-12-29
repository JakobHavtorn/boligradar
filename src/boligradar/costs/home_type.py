"""What the type of a home means for its costs, where no amount can say it."""

from __future__ import annotations

from boligradar.costs.remark import Remark
from boligradar.model import Home, HomeType


def home_type_remarks(home: Home) -> list[Remark]:
    match home.home_type:
        case HomeType.HOLIDAY_HOME:
            return [_USE_OF_A_HOLIDAY_HOME, _HEATING_OF_A_HOLIDAY_HOME]
        case HomeType.COOPERATIVE_HOME:
            return [_debt(home), _LOAN_FOR_A_SHARE, _QUESTIONS_ABOUT_A_SHARE]
        case HomeType.PLOT:
            return [_NO_BUILDING, _use_of(home)]
        case HomeType.HOUSE | HomeType.TERRACED_HOUSE | HomeType.APARTMENT:
            return []


_USE_OF_A_HOLIDAY_HOME = Remark(
    "Use of a holiday home",
    "You may live there from March to October, and in winter for weekends and short stays only. A pensioner "
    "who has owned it for one year may normally live there all year. Ask the municipality about other cases.",
)
_HEATING_OF_A_HOLIDAY_HOME = Remark(
    "Heating of a holiday home",
    "Not counted here, because it depends on how much you use the home. Ask to see the seller's bills.",
)
_LOAN_FOR_A_SHARE = Remark(
    "Loan for a share",
    "You buy a share in an association, and cannot mortgage it. So the whole loan is a bank loan, at the "
    "bank rate of the settings. The rate can differ much from one association to another. Ask the bank.",
)
_QUESTIONS_ABOUT_A_SHARE = Remark(
    "Ask about the share",
    "The law sets a highest price for it, and you can be liable for a part of the debt of the association. "
    "Ask the agent for both in writing. Ask the bank whether any tax on the purchase comes on top.",
)
_NO_BUILDING = Remark(
    "A plot without a building",
    "The price and the monthly cost hold no house, no soil test, and no connection to water, sewer and "
    "power. Ask the agent what the seller has paid for.",
)


def _debt(home: Home) -> Remark:
    label = "Net debt of the association"
    price, technical = home.fields.price, home.fields.technical_price
    rule = "The fee pays for it, so we do not add it to your loan."
    if price is None or technical is None:
        return Remark(label, f"Not known, because the listing does not state the technical price. {rule}")
    if technical < price:
        return Remark(
            label, f"Not known, because the technical price is lower than the price. Ask the agent. {rule}"
        )
    debt = f"{technical - price:,.0f}".replace(",", ".")
    return Remark(
        label,
        f"Your part of it is {debt} kr. That is its debt without its cash and other current assets. The "
        f"technical price is the price and this part together. {rule} "
        "Ask for the accounts, and whether the interest of its loans can rise.",
        is_known=True,
    )


def _use_of(home: Home) -> Remark:
    label = "What you may build"
    match home.fields.is_for_all_year:
        case True:
            text = "The plot is for a home to live in all year."
        case False:
            text = "The plot is for a holiday home, so you may not live there all year."
        case None:
            text = "The listing does not say whether the plot is for a holiday home or for a home all year."
    return Remark(label, f"{text} The local plan and the municipality decide the rest.")
