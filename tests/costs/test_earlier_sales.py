from datetime import date
from decimal import Decimal

import pytest
from tests.homes import subject

from boligradar.costs.earlier_sales import quarter_of, since_last_sale
from boligradar.model import HomeType, PriceIndex, Sale

TODAY = date(2026, 6, 1)
INDEX = PriceIndex(
    houses={"2016K2": Decimal(80), "2026K1": Decimal(120)},
    apartments={"2016K2": Decimal(50), "2026K1": Decimal(100)},
    holiday_homes={"2016K2": Decimal(40), "2026K1": Decimal(100)},
)


def sale(year, price, **more):
    return Sale(date=date(year, 6, 1), price=Decimal(price), **more)


def compare(*sales, price=4_000_000, home_type=HomeType.HOUSE, index=INDEX):
    home = subject(home_type=home_type, price=price, registers={"price_index": index}).home
    return since_last_sale(home, sales, TODAY)


def test_compares_with_the_last_normal_sale():
    found = compare(sale(2016, 2_000_000), sale(1999, 500_000), sale(2020, 100_000, is_normal=False))
    assert (found.sale.date.year, found.difference, found.change) == (2016, 2_000_000, 1)
    # Twice the price in ten years is 7.2% per year.
    assert found.yearly == pytest.approx(Decimal("0.0718"), abs=Decimal("0.0001"))


@pytest.mark.parametrize(
    ("home_type", "rise"),
    [
        (HomeType.HOUSE, "0.5"),
        (HomeType.TERRACED_HOUSE, "0.5"),
        (HomeType.APARTMENT, "1"),
        (HomeType.HOLIDAY_HOME, "1.5"),
    ],
)
def test_the_prices_around_the_home_are_those_of_its_type(home_type, rise):
    found = compare(sale(2016, 2_000_000), home_type=home_type)
    assert (found.market, found.market_until) == (Decimal(rise), "2026K1")


def test_a_pace_per_year_needs_a_year():
    recent = Sale(date=date(2026, 1, 1), price=Decimal(3_900_000))
    assert compare(recent).yearly is None


def test_nothing_to_compare_without_a_price_or_a_normal_sale():
    assert compare(sale(2016, 2_000_000), price=None) is None
    assert compare(sale(2016, 2_000_000, is_normal=False)) is None
    assert compare() is None


@pytest.mark.parametrize("home_type", [HomeType.COOPERATIVE_HOME, HomeType.PLOT])
def test_no_index_follows_the_prices_of_shares_and_plots(home_type):
    assert compare(sale(2016, 2_000_000), home_type=home_type).market is None


def test_a_sale_before_the_index_has_no_market():
    assert compare(sale(1985, 400_000)).market is None
    assert compare(sale(2016, 2_000_000), index=None).market is None


def test_the_quarter_of_a_day():
    days = [date(2015, 1, 1), date(2015, 3, 31), date(2015, 4, 1), date(2015, 12, 31)]
    assert [quarter_of(day) for day in days] == ["2015K1", "2015K1", "2015K2", "2015K4"]
