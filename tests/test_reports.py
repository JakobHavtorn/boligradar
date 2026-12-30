from datetime import date
from decimal import Decimal

import pytest

from boligradar.model import Address, DocumentKind, Parcel
from boligradar.reports import names_address, names_parcel, read_first_page

ADDRESS = Address(street="Prøvevej 7, 1. tv.", postcode="8000", city="Aarhus C")
PAGE = """Tilstandsrapport
Prøvevej 7, 1. tv.
8000 Aarhus C
Matrikel: 12a, Opdigtet By, Aarhus Jorder
Rapportnummer: TR-20-123456
Rapporten er gyldig fra 01.03.2026 til 01.09.2026"""


def test_page_1_of_a_condition_report_gives_its_kind_period_and_number():
    page = read_first_page(PAGE)
    assert page.kind is DocumentKind.CONDITION
    assert page.period == (date(2026, 3, 1), date(2026, 9, 1))
    assert page.number == "TR-20-123456"


def test_an_electrical_report_names_the_condition_report_and_is_still_electrical():
    page = read_first_page(
        "Elinstallationsrapport\nHører til tilstandsrapporten\n"
        "Gyldighedsperiode: 2. januar 2026 - 2. juli 2026"
    )
    assert page.kind is DocumentKind.ELECTRICAL
    assert page.period == (date(2026, 1, 2), date(2026, 7, 2))


def test_a_page_without_a_known_form_gives_unknown_and_not_a_guess():
    page = read_first_page("Salgsopstilling\nDato 31.12.2026")
    assert page == (None, (None, None), None)


@pytest.mark.parametrize(
    ("text", "names"),
    [
        (PAGE, True),
        ("Prøvevej  7,\n1. tv. 8000 Aarhus", True),
        ("Prøvevej 70, 8000 Aarhus", False),
        ("Prøvevej 7-9, 8000 Aarhus", False),
        ("Prøvevej 7, 8200 Aarhus N", False),
    ],
)
def test_the_page_names_the_address_by_street_number_and_postcode(text, names):
    assert names_address(text, ADDRESS) is names


def test_the_page_names_a_parcel_by_number_and_district():
    parcel = Parcel(number="12a", district="Aarhus Jorder", area=Decimal(700))
    assert names_parcel(PAGE, (parcel,))
    assert not names_parcel(PAGE, (parcel.model_copy(update={"number": "12"}),))
    assert not names_parcel(PAGE, (parcel.model_copy(update={"district": "Viby By"}),))
