"""All texts are invented. We may not copy a page of OIS into this repository."""

from datetime import date
from decimal import Decimal

import pytest

from boligradar.model import Sale
from boligradar.registers.pasted_sales import read_sales

NEW = Sale(date=date(2015, 3, 2), price=Decimal(2_450_000))
OLD = Sale(date=date(1998, 11, 30), price=Decimal(900_000), is_normal=False)

ROWS = """
Salgsoplysninger
Dato\tKøbesum\tOverdragelse
02-03-2015\t2.450.000 kr.\tAlmindelig fri handel
30-11-1998\t900.000 kr.\tFamilieoverdragelse
"""
LABELS_ABOVE = """
Salg
Overdragelsesmåde
Almindelig fri handel
Købsaftaledato
2. marts 2015
Overtagelsesdato
1. maj 2015
Kontant købesum
2.450.000,00
Overdragelsesmåde
Familieoverdragelse
Overtagelsesdato
30. november 1998
Kontant købesum
900.000,00
"""
LABELS_BESIDE = """
Overtagelsesdato: 01.05.2015
Købsaftaledato: 2015-03-02
Købesum: kr. 2450000
Type: Frit salg
Overtagelsesdato: 30.11.1998
Købesum: kr. 900000
Type: Øvrig
"""


@pytest.mark.parametrize("text", [ROWS, LABELS_ABOVE, LABELS_BESIDE])
def test_reads_sales_in_the_usual_forms(text):
    assert read_sales(text) == [NEW, OLD]


def test_a_valuation_or_a_loan_on_the_same_page_is_not_a_sale():
    page = "Ejendomsværdi\n01-10-2012 1.900.000 kr.\nLån\n05-05-2016 1.000.000 kr." + ROWS
    assert read_sales(page) == [NEW, OLD]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Købesum 2.450.000 kr.",
        "Handel 02-03-2015",
        "Salg 31-02-2015 2.450.000 kr.",
        "Salg 02-03-2015, matrikel 1234, 0 kr.",
    ],
)
def test_a_sale_needs_a_real_date_and_a_price(text):
    assert read_sales(text) == []


def test_the_same_sale_twice_counts_once():
    assert read_sales(ROWS + ROWS) == [NEW, OLD]
