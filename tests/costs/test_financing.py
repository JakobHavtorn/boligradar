from datetime import date
from decimal import Decimal

import pytest
from boligregner.engine import calculate
from boligregner.models import CalculatorInput, FinancingAlternative

from boligradar.costs.financing import MORTGAGE_SHARE, LoanTerms, PurchaseRates, finance, loan_specs
from boligradar.model import LoanChoice, LoanType

RATES = PurchaseRates()
TERMS = LoanTerms()


def buy(price=3_000_000, cash=600_000, terms=TERMS):
    return finance(Decimal(price), Decimal(cash), terms, RATES)


@pytest.mark.parametrize("cash", [0, 100_000, 600_000, 900_000, 2_900_000])
def test_the_loan_is_price_plus_purchase_costs_minus_cash(cash):
    result = buy(cash=cash)
    costs = sum(cost.amount for cost in result.costs)
    assert result.loan == pytest.approx(3_000_000 + costs - cash)


@pytest.mark.parametrize("cash", [0, 600_000, 900_000])
def test_the_costs_follow_the_rates(cash):
    result = buy(cash=cash)
    costs = {cost.label: cost.amount for cost in result.costs}
    registrations = 2 if result.bank_loan else 1
    assert costs["Registration of the deed"] == Decimal(1850 + 18_000)
    assert costs["Registration of the loans"] == pytest.approx(
        registrations * 1825 + result.loan * Decimal("0.0125")
    )
    assert costs["Trading of the bonds"] == pytest.approx(result.mortgage * Decimal("0.0035"))


def test_a_bank_covers_what_the_mortgage_may_not():
    small_cash, large_cash = buy(cash=100_000), buy(cash=900_000)
    assert small_cash.mortgage == Decimal(2_400_000)
    assert small_cash.bank_loan > 0
    assert large_cash.mortgage < Decimal(2_400_000)
    assert large_cash.bank_loan == 0


@pytest.mark.parametrize("cash", [3_032_850, 9_000_000])
def test_enough_cash_gives_no_loan_and_no_payment(cash):
    result = buy(cash=cash)
    assert (result.loan, result.payment) == (0, 0)
    assert "Registration of the loans" not in {cost.label for cost in result.costs}


def test_the_payment_agrees_with_the_annuity_formula():
    def annuity(loan, rate, months):
        return loan * rate / (1 - (1 + rate) ** -months)

    result = buy(cash=100_000)
    mortgage, bank_loan = float(result.mortgage), float(result.bank_loan)
    by_hand = annuity(mortgage, 0.04 / 12, 360) + mortgage * 0.006 / 12 - mortgage * 0.04 / 12 * 0.336
    by_hand += annuity(bank_loan, 0.055 / 12, 240) - bank_loan * 0.055 / 12 * 0.336
    assert float(result.payment) == pytest.approx(by_hand, abs=1)


@pytest.mark.parametrize("cash", [0, 400_000])
def test_scaling_agrees_with_asking_the_calculator_for_this_home(cash):
    result = buy(cash=cash)
    question = CalculatorInput(
        desired_provenu=result.loan,
        alternatives=[
            FinancingAlternative(label="Loan", components=loan_specs(TERMS, result.mortgage / result.loan))
        ],
        start_date=date(2026, 1, 1),
        tax_rate=TERMS.tax_rate / 100,
    )
    [answer] = calculate(question).alternatives
    assert float(result.payment) == pytest.approx(float(answer.ydelse_after_tax), abs=10)


def test_the_mortgage_share_is_the_one_for_a_home():
    assert Decimal("0.80") == MORTGAGE_SHARE


def test_a_search_changes_only_what_it_chooses():
    base = LoanTerms(interest_rate_entered=date(2026, 1, 1))
    longer = base.changed_by(LoanChoice(term_years=20, type=LoanType.F5))
    assert (longer.term_years, longer.interest_rate) == (20, Decimal(4))
    assert longer.interest_rate_entered == date(2026, 1, 1)
    other = base.changed_by(LoanChoice(interest_rate=Decimal(3), interest_rate_entered=date(2026, 5, 1)))
    assert other.interest_rate_entered == date(2026, 5, 1)
