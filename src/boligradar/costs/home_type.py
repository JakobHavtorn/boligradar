"""What the type of a home means for its costs, where no amount can say it."""

from __future__ import annotations

from boligradar.costs.remark import Remark
from boligradar.model import Home, HomeType, TextKey, danish, sentence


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
    sentence(TextKey.REMARK_HOLIDAY_USE),
    sentence(TextKey.REMARK_HOLIDAY_USE_TEXT),
)
_HEATING_OF_A_HOLIDAY_HOME = Remark(
    sentence(TextKey.REMARK_HOLIDAY_HEATING),
    sentence(TextKey.REMARK_HOLIDAY_HEATING_TEXT),
)
_LOAN_FOR_A_SHARE = Remark(
    sentence(TextKey.REMARK_SHARE_LOAN),
    sentence(TextKey.REMARK_SHARE_LOAN_TEXT),
)
_QUESTIONS_ABOUT_A_SHARE = Remark(
    sentence(TextKey.REMARK_SHARE_QUESTIONS),
    sentence(TextKey.REMARK_SHARE_QUESTIONS_TEXT),
)
_NO_BUILDING = Remark(
    sentence(TextKey.REMARK_NO_BUILDING),
    sentence(TextKey.REMARK_NO_BUILDING_TEXT),
)


def _debt(home: Home) -> Remark:
    price, technical = home.fields.price, home.fields.technical_price
    if price is None or technical is None:
        return Remark(sentence(TextKey.REMARK_DEBT), sentence(TextKey.REMARK_DEBT_NOT_KNOWN))
    if technical < price:
        return Remark(sentence(TextKey.REMARK_DEBT), sentence(TextKey.REMARK_DEBT_LOWER))
    debt = danish(technical - price)
    return Remark(sentence(TextKey.REMARK_DEBT), sentence(TextKey.REMARK_DEBT_PART, debt), is_known=True)


def _use_of(home: Home) -> Remark:
    match home.fields.is_for_all_year:
        case True:
            text = TextKey.REMARK_BUILD_ALL_YEAR
        case False:
            text = TextKey.REMARK_BUILD_HOLIDAY
        case None:
            text = TextKey.REMARK_BUILD_UNKNOWN
    return Remark(sentence(TextKey.REMARK_BUILD), sentence(text))
