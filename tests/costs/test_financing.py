from datetime import date
from decimal import Decimal

import pytest
from boligregner.engine import calculate
from boligregner.models import CalculatorInput, FinancingAlternative, TaxDeduction

from boligradar.costs.financing import (
    EXAMPLE_RATES,
    SEARCH,
    LoanRates,
    LoanSettings,
    LoanTerms,
    PurchaseRates,
    finance,
    loan_specs,
)
from boligradar.model import HomeType, LoanChoice, LoanType, in_english

RATES = PurchaseRates()
TERMS = LoanTerms()


def buy(price=3_000_000, cash=600_000, terms=TERMS, home_type=HomeType.HOUSE):
    return finance(home_type, Decimal(price), Decimal(cash), terms, RATES)


@pytest.mark.parametrize("cash", [0, 100_000, 600_000, 900_000, 2_900_000])
def test_the_loan_is_price_plus_purchase_costs_minus_cash(cash):
    result = buy(cash=cash)
    costs = sum(cost.amount for cost in result.costs)
    assert result.loan == pytest.approx(3_000_000 + costs - cash)


@pytest.mark.parametrize("cash", [0, 600_000, 900_000])
def test_the_costs_follow_the_rates(cash):
    result = buy(cash=cash)
    costs = {in_english(cost.label): cost.amount for cost in result.costs}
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


@pytest.mark.parametrize(
    ("home_type", "most"),
    [
        (HomeType.HOUSE, 2_400_000),
        (HomeType.TERRACED_HOUSE, 2_400_000),
        (HomeType.APARTMENT, 2_400_000),
        (HomeType.HOLIDAY_HOME, 2_250_000),
        (HomeType.PLOT, 1_200_000),
        (HomeType.COOPERATIVE_HOME, 0),
    ],
)
def test_the_type_decides_how_much_a_mortgage_covers(home_type, most):
    result = buy(cash=0, home_type=home_type)
    assert result.mortgage == most
    assert result.bank_loan == result.loan - most > 0


def test_a_share_has_one_bank_loan_and_no_deed():
    """300,000 kr. of loan, with one registration of 1,825 kr. and 1.25%, and one fee."""
    result = buy(price=1_000_000, cash=700_000, home_type=HomeType.COOPERATIVE_HOME)
    costs = {in_english(cost.label): cost.amount for cost in result.costs}
    assert costs.keys() == {"Lawyer", "Survey", "Registration of the loans", "Loan fees"}
    assert costs["Registration of the loans"] == pytest.approx(1825 + result.loan * Decimal("0.0125"))
    assert costs["Loan fees"] == RATES.bank_loan_fee


def test_a_plot_has_nothing_to_survey():
    assert "Survey" not in {in_english(cost.label) for cost in buy(home_type=HomeType.PLOT).costs}


@pytest.mark.parametrize("cash", [3_032_850, 9_000_000])
def test_enough_cash_gives_no_loan_and_no_payment(cash):
    result = buy(cash=cash)
    assert (result.loan, result.payment) == (0, 0)
    assert "Registration of the loans" not in {in_english(cost.label) for cost in result.costs}


def test_the_payment_agrees_with_the_annuity_formula():
    def annuity(loan, rate, months):
        return loan * rate / (1 - (1 + rate) ** -months)

    result = buy(cash=100_000)
    mortgage, bank_loan = float(result.mortgage), float(result.bank_loan)
    before_tax = annuity(mortgage, 0.04 / 12, 360) + mortgage * 0.006 / 12
    before_tax += annuity(bank_loan, 0.055 / 12, 240)
    deductible = mortgage * 0.046 + bank_loan * 0.055
    assert deductible > 100_000
    tax_value = 100_000 * 0.336 + (deductible - 100_000) * 0.256
    assert float(result.payment) == pytest.approx(before_tax - tax_value / 12, abs=1)


def test_one_person_reaches_the_limit_before_a_couple():
    one_person = TERMS.model_copy(update={"tax_deduction": "one_person"})
    small, large = {"price": 1_000_000, "cash": 300_000}, {"price": 5_000_000, "cash": 1_000_000}
    assert buy(**small, terms=one_person).payment == buy(**small).payment
    extra = buy(**large, terms=one_person).payment - buy(**large).payment
    assert extra == pytest.approx(50_000 * Decimal("0.08") / 12)


def terms_of(loan_type, interest_only_years=0, **changes):
    rates = {"rates": EXAMPLE_RATES[loan_type], "interest_only_years": interest_only_years}
    return TERMS.model_copy(update={"type": loan_type} | rates | changes)


@pytest.mark.parametrize("interest_only_years", [0, 10])
@pytest.mark.parametrize("loan_type", LoanType)
@pytest.mark.parametrize("tax_deduction", ["one_person", "couple"])
@pytest.mark.parametrize("cash", [0, 400_000, 2_000_000])
@pytest.mark.parametrize("home_type", [HomeType.HOUSE, HomeType.HOLIDAY_HOME, HomeType.PLOT])
def test_the_payment_agrees_with_asking_the_calculator_for_this_home(
    home_type, cash, tax_deduction, loan_type, interest_only_years
):
    terms = terms_of(loan_type, interest_only_years, tax_deduction=tax_deduction)
    result = buy(cash=cash, terms=terms, home_type=home_type)
    mortgage, bank_loan = loan_specs(terms, result.mortgage / result.loan)
    if loan_type is LoanType.FIXED:
        # The calculator subtracts a kursfradrag of 0.10, which our purchase costs have already. At this kurs
        # the loan pays out its whole debt, so both sides have the same loan.
        mortgage = mortgage.model_copy(update={"kurs": Decimal("100.10")})
    question = CalculatorInput(
        desired_provenu=result.loan,
        alternatives=[FinancingAlternative(label="Loan", components=[mortgage, bank_loan])],
        start_date=date(2026, 1, 1),
        tax_rate=terms.tax_rate / 100,
        tax_deduction=TaxDeduction(tax_deduction),
    )
    [answer] = calculate(question).alternatives
    assert float(result.payment) == pytest.approx(float(answer.monthly_ydelse_after_tax), abs=10)
    if not interest_only_years:
        assert result.payment_after is None
        return
    # After the interest-only years the debt is the same, the years are fewer, and the bidrag is lower.
    after = mortgage.model_copy(
        update={
            "interest_only_years": 0,
            "maturity_years": mortgage.maturity_years - interest_only_years,
            "bidragssats": terms.rates.contribution_rate / 100,
        }
    )
    question = question.model_copy(
        update={"alternatives": [FinancingAlternative(label="Loan", components=[after, bank_loan])]}
    )
    [answer_after] = calculate(question).alternatives
    assert result.payment_after is not None
    assert float(result.payment_after) == pytest.approx(float(answer_after.monthly_ydelse_after_tax), abs=10)
    assert result.payment < result.payment_after


def test_the_loan_for_a_share_agrees_with_the_calculator():
    result = buy(cash=1_000_000, home_type=HomeType.COOPERATIVE_HOME)
    # The calculator wants a mortgage in every loan, so it gets a very small one.
    question = CalculatorInput(
        desired_provenu=result.loan,
        alternatives=[FinancingAlternative(label="Loan", components=loan_specs(TERMS, Decimal("0.001")))],
        start_date=date(2026, 1, 1),
        tax_rate=TERMS.tax_rate / 100,
        tax_deduction=TaxDeduction(TERMS.tax_deduction),
    )
    [answer] = calculate(question).alternatives
    assert float(result.payment) == pytest.approx(float(answer.monthly_ydelse_after_tax), abs=10)


def test_the_kursfradrag_is_not_counted_twice():
    fixed, flexible = (
        buy(terms=TERMS.model_copy(update={"type": one})) for one in (LoanType.FIXED, LoanType.F5)
    )
    assert float(fixed.payment) == pytest.approx(float(flexible.payment), abs=0.01)


def test_a_search_changes_only_what_it_chooses():
    base = LoanSettings()
    longer = base.terms(LoanChoice(term_years=20, type=LoanType.F5, interest_only_years=5))
    assert (longer.term_years, longer.interest_only_years, longer.rates) == (
        20,
        5,
        EXAMPLE_RATES[LoanType.F5],
    )
    other = base.terms(LoanChoice(interest_rate=Decimal(3), interest_rate_entered=date(2026, 5, 1)))
    assert (other.rates.interest_rate, other.rates.entered, other.rates.source) == (
        Decimal(3),
        date(2026, 5, 1),
        SEARCH,
    )
    assert other.rates.contribution_rate == EXAMPLE_RATES[LoanType.FIXED].contribution_rate
    assert base.terms(LoanChoice()) == LoanTerms()  # A search from before has no interest-only years.


def test_another_source_gives_the_rates_and_the_search_still_wins():
    class Live:
        def rates_of(self, loan_type):
            return LoanRates(
                interest_rate=Decimal("2.2"),
                contribution_rate=Decimal("0.9"),
                interest_only_contribution_rate=Decimal("1.2"),
                entered=date(2026, 12, 31),
                source=f"live {loan_type}",
            )

    terms = LoanSettings().terms(LoanChoice(type=LoanType.DESTR), Live())
    assert (terms.rates.interest_rate, terms.rates.source) == (Decimal("2.2"), "live destr")
    own = LoanSettings().terms(LoanChoice(type=LoanType.DESTR, interest_rate=Decimal(3)), Live())
    assert (own.rates.interest_rate, own.rates.contribution_rate, own.rates.source) == (
        Decimal(3),
        Decimal("0.9"),
        SEARCH,
    )


def test_a_choice_follows_the_rules_for_interest_only_years():
    with pytest.raises(ValueError, match="less than or equal to 10"):
        LoanChoice(interest_only_years=11)
