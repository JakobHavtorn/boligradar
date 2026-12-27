from decimal import Decimal

import pytest
from tests.homes import stated, subject, with_market

from boligradar.model import HomeType, Status
from boligradar.search.fields import FIELDS
from boligradar.search.market import Basis, Gap, Market

KM = 1 / 111.32  # in degrees of latitude


def home(number, per_m2=20_000, area=100, north=0.0, east=0.0, **changes):
    """A home at some kilometres from the first one. Without a place, `north` is None."""
    place = {} if north is None else {"latitude": 56 + north * KM, "longitude": 10 + east * KM}
    return subject(number, price=per_m2 * area, living_area=area, **place, **changes)


def compare(one, *others, basis=Basis.SIMILAR):
    return Market(each.home for each in (one, *others)).compare(one.home, basis)


def ids(comparison):
    return sorted(other.id for other in comparison.others)


def test_a_home_is_compared_with_the_median_of_the_others():
    others = [
        home(number, per_m2) for number, per_m2 in enumerate([10_000, 19_000, 20_000, 21_000, 90_000], 2)
    ]
    found = compare(home(1, 18_000), *others)
    assert (found.percent, found.median, found.gap) == (Decimal(-10), Decimal(20_000), None)
    assert ids(found) == [2, 3, 4, 5, 6]
    assert compare(home(1, 23_000), *others).percent == Decimal(15)


def test_similar_homes_have_the_same_type_about_the_same_area_and_are_near():
    others = [
        home(2, area=75),
        home(3, area=125),
        home(4, area=74),
        home(5, area=126),
        home(6, home_type=HomeType.TERRACED_HOUSE),
        home(7, north=1.99),
        home(8, north=2.01),
        # One degree of longitude is 0.56 of one of latitude here.
        home(9, east=-3.5),
        home(10, east=3.65),
        home(11, north=None),
        home(12, postcode="8700"),
    ]
    assert ids(compare(home(1), *others)) == [2, 3, 7, 9, 12]


def test_the_postcode_compares_apartments_with_apartments_only():
    houses = [home(1, north=None), home(2, area=400), home(3, home_type=HomeType.TERRACED_HOUSE)]
    apartments = [home(number, home_type=HomeType.APARTMENT) for number in (4, 5)]
    everything = [*houses, *apartments, home(6, postcode="8700")]
    assert ids(compare(*everything, basis=Basis.POSTCODE)) == [2, 3]
    assert ids(compare(apartments[0], *houses, apartments[1], basis=Basis.POSTCODE)) == [5]


@pytest.mark.parametrize("basis", Basis)
def test_with_fewer_than_five_others_the_value_is_unknown_and_the_count_is_not(basis):
    others = [home(number) for number in range(2, 7)]
    assert compare(home(1), *others, basis=basis).percent == 0
    few = compare(home(1), *others[:4], basis=basis)
    assert (few.percent, few.gap, len(few.others)) == (None, Gap.TOO_FEW, 4)


def test_a_home_without_a_price_or_a_place_says_so():
    others = [home(number) for number in range(2, 7)]
    assert compare(subject(1, living_area=100), *others).gap is Gap.NO_PRICE
    assert compare(home(1, north=None), *others).gap is Gap.NO_PLACE
    assert compare(home(1, north=None), *others, basis=Basis.POSTCODE).percent == 0


def test_only_homes_for_sale_count_and_a_sold_home_is_still_compared():
    listing = stated(status=Status.SOLD, price=Decimal(3_000_000), living_area=Decimal(100))
    sold = home(1).home.model_copy(update={"listings": (listing,)})
    others = [home(number) for number in range(2, 7)]
    market = Market([sold, *(one.home for one in others)])
    assert market.compare(sold, Basis.POSTCODE).percent == 50
    assert len(market.compare(others[0].home, Basis.POSTCODE).others) == 4


def test_a_possible_duplicate_is_no_other_home():
    twice = home(1).home.model_copy(update={"possible_duplicates": (2,)})
    market = Market([twice, *(home(number).home for number in range(2, 8))])
    assert ids(market.compare(twice, Basis.SIMILAR)) == [3, 4, 5, 6, 7]


def test_the_fields_give_the_percentages():
    homes = with_market(home(1, 25_000), *(home(number) for number in range(2, 7)))
    assert [FIELDS[key].read(homes[0]) for key in ("price_vs_similar", "price_vs_postcode")] == [25, 25]
