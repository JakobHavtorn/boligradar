"""What it costs to buy a home, how large the loan becomes, and what the loan costs per month.

`dk-mortgage-calculator` does the loan calculation. This module decides what to ask it.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from functools import lru_cache
from typing import Literal, NamedTuple

from boligregner import LoanType as CalculatorLoanType
from boligregner.engine import calculate
from boligregner.models import (
    LTV_BRACKETS,
    TAX_NEDSLAG,
    TAX_NEDSLAG_LIMITS,
    CalculatorInput,
    Ejendomstype,
    FinancingAlternative,
    LoanComponent,
    LoanSpec,
    TaxDeduction,
)

from boligradar.model import Frozen, HomeType, LoanChoice, LoanType

_ZERO = Decimal(0)
_HUNDRED = Decimal(100)
_MONTHS = 12
# How much of the price a mortgage may cover. A bank loan covers the rest. The calculator does not have plots.
# Their limit is from Finans Danmark, read on 28 December 2026:
# https://finansdanmark.dk/gode-raad/forstaa-dit-realkreditlaan/laanegraenser-loebetider-og-afdragsfrihed
# A share in an association is not real property, so a buyer cannot mortgage it.
MORTGAGE_SHARES: Mapping[HomeType, Decimal] = {
    HomeType.HOUSE: LTV_BRACKETS[Ejendomstype.PRIVATE],
    HomeType.TERRACED_HOUSE: LTV_BRACKETS[Ejendomstype.PRIVATE],
    HomeType.APARTMENT: LTV_BRACKETS[Ejendomstype.PRIVATE],
    HomeType.HOLIDAY_HOME: LTV_BRACKETS[Ejendomstype.LEISURE],
    HomeType.COOPERATIVE_HOME: _ZERO,
    HomeType.PLOT: Decimal("0.40"),
}


class PurchaseRates(Frozen):
    """Amounts in kr., and rates in percent. The settings file names the source of each."""

    deed_tax_fixed: Decimal = Decimal(1850)
    deed_tax_rate: Decimal = Decimal("0.6")
    mortgage_tax_fixed: Decimal = Decimal(1825)
    mortgage_tax_rate: Decimal = Decimal("1.25")
    loan_fees: Decimal = Decimal(9000)
    bank_loan_fee: Decimal = Decimal(7600)
    trading_rate: Decimal = Decimal("0.35")
    lawyer: Decimal = Decimal(8000)
    survey: Decimal = Decimal(5000)


class LoanTerms(Frozen):
    """The loan that a search uses. Rates are in percent per year."""

    type: LoanType = LoanType.FIXED
    term_years: int = 30
    interest_rate: Decimal = Decimal(4)
    interest_rate_entered: date | None = None
    contribution_rate: Decimal = Decimal("0.6")  # bidrag to the mortgage institution
    bank_interest_rate: Decimal = Decimal("5.5")
    bank_term_years: int = 20
    tax_rate: Decimal = Decimal("33.6")  # the tax value of interest and bidrag up to the yearly limit
    # Whose limit counts. A couple has twice the limit of one person.
    tax_deduction: Literal["one_person", "couple"] = "couple"

    def changed_by(self, choice: LoanChoice) -> LoanTerms:
        """These terms with what a search chose instead."""
        chosen = choice.model_dump(exclude_none=True)
        if choice.interest_rate is None:
            chosen.pop("interest_rate_entered", None)
        elif choice.interest_rate_entered is None:
            chosen["interest_rate_entered"] = None
        return self.model_copy(update=chosen)


class Cost(NamedTuple):
    label: str
    amount: Decimal


class Financing(NamedTuple):
    costs: list[Cost]
    mortgage: Decimal
    bank_loan: Decimal
    payment: Decimal  # per month, after tax, in the first year
    mortgage_share: Decimal  # the most that a mortgage may cover, as a part of the price

    @property
    def loan(self) -> Decimal:
        return self.mortgage + self.bank_loan


def finance(
    home_type: HomeType, price: Decimal, cash: Decimal, terms: LoanTerms, rates: PurchaseRates
) -> Financing:
    """The loan is price plus purchase costs minus cash. Some costs depend on the loan, so we solve for it."""
    share = MORTGAGE_SHARES[home_type]
    costs = [Cost("Lawyer", rates.lawyer)]
    if home_type is not HomeType.COOPERATIVE_HOME:  # The buyer of a share gets no deed.
        deed_tax = rates.deed_tax_fixed + price * rates.deed_tax_rate / _HUNDRED
        costs.insert(0, Cost("Registration of the deed", deed_tax))
    if home_type.has_building:
        costs.append(Cost("Survey", rates.survey))
    needed = price + _total(costs) - cash
    if needed <= 0:
        return Financing(costs, _ZERO, _ZERO, _ZERO, share)

    tax, trading = rates.mortgage_tax_rate / _HUNDRED, rates.trading_rate / _HUNDRED
    most = price * share
    fees = rates.loan_fees
    registrations = 1
    mortgage = (needed + rates.mortgage_tax_fixed + fees) / (1 - tax - trading)
    bank_loan = _ZERO
    if mortgage > most:
        mortgage = most
        if mortgage:
            registrations = 2
            fees += rates.bank_loan_fee
        else:
            fees = rates.bank_loan_fee
        bank_loan = (needed + registrations * rates.mortgage_tax_fixed + fees + mortgage * trading) / (
            1 - tax
        ) - mortgage
    costs += [
        Cost(
            "Registration of the loans",
            registrations * rates.mortgage_tax_fixed + (mortgage + bank_loan) * tax,
        ),
        Cost("Loan fees", fees),
    ]
    if mortgage:
        costs.append(Cost("Trading of the bonds", mortgage * trading))
    per_krone = _payment_per_krone(terms)
    before_tax = mortgage * per_krone.mortgage + bank_loan * per_krone.bank_loan
    payment = before_tax - _yearly_tax_value(mortgage, bank_loan, terms) / _MONTHS
    return Financing(costs, mortgage, bank_loan, payment, share)


def _yearly_tax_value(mortgage: Decimal, bank_loan: Decimal, terms: LoanTerms) -> Decimal:
    """What the interest and bidrag of both loans save in tax, at the rate of the first month.

    Above a yearly limit the tax value is lower. The limit counts for both loans together, so this part does
    not grow in step with the loan.
    """
    deductible = mortgage * (terms.interest_rate + terms.contribution_rate) / _HUNDRED
    deductible += bank_loan * terms.bank_interest_rate / _HUNDRED
    rate = terms.tax_rate / _HUNDRED
    limit = TAX_NEDSLAG_LIMITS[TaxDeduction(terms.tax_deduction)]
    assert limit is not None
    above = max(_ZERO, deductible - limit)
    return deductible * rate - above * min(rate, TAX_NEDSLAG)


def _total(costs: list[Cost]) -> Decimal:
    return sum((cost.amount for cost in costs), _ZERO)


class _PerKrone(NamedTuple):
    mortgage: Decimal
    bank_loan: Decimal


@lru_cache(maxsize=256)
def _payment_per_krone(terms: LoanTerms) -> _PerKrone:
    """Monthly payment before tax for each krone of debt.

    A payment before tax grows in step with its loan, so one call to the calculator serves all homes. Without
    this, a new budget would need one call per home, and the list would not keep up with the user. The
    calculator rounds each loan up to whole thousands, and we do not. The difference is at most about 10 kr.
    per month.

    A fixed-rate loan pays out a little less than its debt, because the calculator subtracts a kursfradrag.
    Our trading rate has that cost already. So we divide by the debt, and not by the amount that we ask for.
    """
    share = Decimal("0.5")
    amount = Decimal(100_000_000)
    question = CalculatorInput(
        desired_provenu=amount,
        alternatives=[FinancingAlternative(label="Loan", components=loan_specs(terms, share))],
        start_date=date(2026, 1, 1),  # the monthly payment does not depend on it
        horizon_years=1,
        rate_shocks=[_ZERO],
    )
    mortgage, bank_loan = calculate(question).alternatives[0].components
    return _PerKrone(
        mortgage.monthly_ydelse_before_tax / mortgage.hovedstol,
        bank_loan.monthly_ydelse_before_tax / bank_loan.hovedstol,
    )


def loan_specs(terms: LoanTerms, mortgage_share: Decimal) -> list[LoanSpec]:
    """The mortgage and the bank loan in the calculator's own terms.

    Both loans have a payment each month, as our costs are per month.
    Purchase costs are already in the amount that we borrow, so the loans have no issue costs here.
    """
    return [
        LoanSpec(
            component=LoanComponent.REALKREDIT,
            loan_type=CalculatorLoanType(terms.type),
            rate=terms.interest_rate / _HUNDRED,
            maturity_years=Decimal(terms.term_years),
            bidragssats=terms.contribution_rate / _HUNDRED,
            provenu_share=mortgage_share,
            payments_per_year=_MONTHS,
        ),
        LoanSpec(
            component=LoanComponent.BANK,
            loan_type=CalculatorLoanType.F1,
            rate=terms.bank_interest_rate / _HUNDRED,
            maturity_years=Decimal(terms.bank_term_years),
            provenu_share=1 - mortgage_share,
            payments_per_year=_MONTHS,
        ),
    ]
