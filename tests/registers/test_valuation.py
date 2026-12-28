from datetime import date
from decimal import Decimal

import httpx2
import pytest
from tests.registers.fake_datafordeler import FakeDatafordeler, live_service, needs_live_key
from tests.registers.map_answers import SITE

from boligradar.registers.base import Found, NotFound, Unavailable
from boligradar.registers.courier import Courier
from boligradar.registers.land_tax import LandTaxRates
from boligradar.registers.statbank import StatBankTable
from boligradar.registers.valuation import ValuationRegister

HOUSE = SITE.model_copy(update={"register_id": "house", "is_house_number": True})
TABLE = "\ufeffOMRÅDE;SKATPRO;TID;INDHOLD\r\n751;1;2026;6,00\r\n"


def valuation(year, mark, value, changed=None):
    return {
        "id": value,
        "aar": year,
        "aendringDato": changed or f"{year}-01-01",
        "ejendomvaerdiBeloeb": value,
        "grundvaerdiBeloeb": value // 2,
        "VURMark": mark,
    }


def rates(reply=TABLE, status=200):
    asked = []

    def answer(request):
        asked.append(dict(request.url.params))
        return httpx2.Response(status, text=reply)

    table = Courier("Prøvestatistik", "https://table.example", httpx2.MockTransport(answer), lambda _: None)
    return LandTaxRates(StatBankTable("EJDSK2", table)), asked


def ask(*valuations, table=None, land="77"):
    links = [{"BFEnummer": 77, "fkEjendomsvurderingID": one["id"]} for one in valuations]
    service = FakeDatafordeler(
        {
            "DAR_Husnummer": [{"id_lokalId": "house", "jordstykke": "p" if land else None}],
            "MAT_Jordstykke": [
                {
                    "id_lokalId": "p",
                    "matrikelnummer": "1a",
                    "ejerlavLokalId": "d",
                    "registreretAreal": 700,
                    "samletFastEjendomLokalId": "77",
                    "status": "Gældende",
                }
            ],
            "MAT_SamletFastEjendom": [
                {
                    "id_lokalId": "77",
                    "BFEnummer": 77,
                    "hovedejendomOpdeltIEjerlejligh": False,
                    "status": "Gældende",
                }
            ],
            "MAT_Ejerlav": [{"id_lokalId": "d", "ejerlavsnavn": "Prøveby"}],
            "VUR_BFEKrydsreference": links,
            "VUR_Ejendomsvurdering": list(valuations),
        }
    ).service
    register = ValuationRegister(service, table or rates()[0], lambda: date(2026, 12, 1))
    [answer] = register.lookup([HOUSE])
    return answer


def test_the_newest_valuation_with_the_tax_rate_of_the_municipality():
    found = ask(valuation(2022, 3, 3_000_000), valuation(2024, 30, 3_400_000)).value
    assert (found.year, found.property_value, found.land_value) == (2024, 3_400_000, 1_700_000)
    assert (found.is_indexed, found.is_from_old_system, found.has_own_land) == (True, False, True)
    assert (found.land_tax_rate, found.tax_year) == (Decimal(6), 2026)


def test_the_new_system_wins_over_a_later_valuation_of_the_old_one():
    new, old = valuation(2020, 3, 4_000_000), valuation(2020, 1, 2_000_000, "2020-10-01")
    assert ask(new, old).value.property_value == 4_000_000
    assert ask(old).value.is_from_old_system


def test_a_home_without_a_valuation_or_land_has_none():
    assert isinstance(ask(), NotFound)
    assert isinstance(ask(valuation(2024, 3, 1_000_000), land=None), NotFound)


@pytest.mark.parametrize(
    ("reply", "status"),
    [
        ("", 200),
        ("OMRÅDE;SKATPRO;TID;INDHOLD\n751;1;2026;..", 200),
        ("OMRÅDE;SKATPRO;TID;INDHOLD\n751;1;2026;0,00", 200),
        (TABLE.replace("751", "615"), 200),
        ("Error", 400),
    ],
)
def test_without_a_tax_rate_the_answer_waits_and_the_next_home_asks_again(reply, status):
    table, asked = rates(reply, status)
    for _ in range(2):
        assert isinstance(ask(valuation(2024, 3, 1_000_000), table=table), Unavailable)
    assert len(asked) == 2


def test_homes_in_one_municipality_share_the_question_about_its_rate():
    table, asked = rates()
    for _ in range(2):
        ask(valuation(2024, 3, 1_000_000), table=table)
    [question] = asked
    assert (question["OMRÅDE"], question["Tid"]) == ("751", "2026")


@needs_live_key
def test_the_real_registers_still_answer_as_expected():
    """The town hall of Copenhagen."""
    hall = HOUSE.model_copy(update={"register_id": "0a3f507a-ec01-32b8-e044-0003ba298018"})
    [answer] = ValuationRegister(live_service()).lookup([hall])
    assert isinstance(answer, Found | NotFound)
    assert LandTaxRates().rate("751", 2026) == Decimal(6)
