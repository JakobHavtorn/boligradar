import os
from decimal import Decimal

import httpx2
import pytest
from tests.registers.map_answers import SITE

from boligradar.registers.base import Found, NotFound, Unavailable
from boligradar.registers.courier import Courier
from boligradar.registers.price_index import _PART_OF, PriceIndexRegister
from boligradar.registers.statbank import StatBankTable

LIVE = "BOLIGRADAR_LIVE_MAP_SERVICES"
TABLE = """OMRÅDE;EJENDOMSKATE;TAL;TID;INDHOLD
09;0111;100;1992K1;24,3
09;0111;100;2026K2;114,2
09;2103;100;1992K1;..
09;2103;100;2026K2;122,9
"""


def register(reply=TABLE, status=200):
    asked = []

    def answer(request):
        asked.append(dict(request.url.params))
        return httpx2.Response(status, text=reply)

    courier = Courier("Prøvestatistik", "https://table.example", httpx2.MockTransport(answer), lambda _: None)
    return PriceIndexRegister(StatBankTable("EJ56", courier)), asked


def test_homes_in_one_part_of_the_country_share_its_numbers():
    prices, asked = register()
    first, second = prices.lookup([SITE, SITE.model_copy(update={"municipality": "615"})])
    assert first == second
    assert first.value.houses == {"1992K1": Decimal("24.3"), "2026K2": Decimal("114.2")}
    assert list(first.value.apartments) == ["2026K2"]
    [question] = asked
    assert (question["OMRÅDE"], question["Tid"]) == ("09", "*")


def test_a_fault_is_asked_again():
    prices, asked = register("<html>Busy</html>")
    assert isinstance(prices.lookup([SITE])[0], Unavailable)
    prices.lookup([SITE])
    assert len(asked) == 2


def test_every_municipality_is_in_one_part():
    assert len(_PART_OF) == 99  # Christiansø is not a municipality, but it has a code.
    unknown = SITE.model_copy(update={"municipality": "999"})
    assert register()[0].lookup([unknown]) == [NotFound()]


@pytest.mark.skipif(LIVE not in os.environ, reason=f"set {LIVE} to call the real services")
def test_the_real_table_still_answers_as_expected():
    [answer] = PriceIndexRegister().lookup([SITE])
    assert isinstance(answer, Found)
    assert answer.value.houses["2026K2"] > answer.value.houses["1992K1"] > 0
