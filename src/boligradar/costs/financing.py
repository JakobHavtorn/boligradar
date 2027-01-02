"""What it costs to buy a home, how large the loan becomes, and what the loan costs per month.

`dk-mortgage-calculator` does the loan calculation. This module decides what to ask it.

The rates of a loan come through `RateSource`. Today the settings are the source, and live rates can
plug in there.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from functools import lru_cache
from typing import Any, Literal, NamedTuple, Protocol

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
from pydantic import model_validator

from boligradar.model import Frozen, HomeType, LoanChoice, LoanType, Sentence, TextKey, sentence

_ZERO = Decimal(0)
_SHORT_RATES = frozenset(
    {LoanType.DESTR, LoanType.CIBOR}
)  # the calculator wants a reference rate and a margin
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


SETTINGS = "settings"  # the source of a rate from the settings file, unless it names another
SEARCH = "search"  # the source of a rate that a search entered
EXAMPLE = "example"  # a rate that nobody entered: an example, not a market rate


class LoanRates(Frozen):
    """The rates of one loan type, in percent per year, and where they come from."""

    interest_rate: Decimal
    contribution_rate: Decimal  # bidrag to the mortgage institution
    # Bidrag while the loan has no repayment. It is higher, because the debt stays high.
    interest_only_contribution_rate: Decimal
    entered: date | None = None  # when somebody read the rate
    source: str = SETTINGS  # who gives the rate: the settings, a search, an example, or the name of a lender

    def contribution(self, *, is_interest_only: bool) -> Decimal:
        return self.interest_only_contribution_rate if is_interest_only else self.contribution_rate


class RateSource(Protocol):
    """Gives the rates of each loan type."""

    def rates_of(self, loan_type: LoanType) -> LoanRates: ...


def _rates(interest: str, contribution: str, interest_only: str) -> LoanRates:
    return LoanRates(
        interest_rate=Decimal(interest),
        contribution_rate=Decimal(contribution),
        interest_only_contribution_rate=Decimal(interest_only),
        source=EXAMPLE,
    )


# Examples, not market rates, for each type that the settings file leaves out. The page says so.
# A loan with a rate that changes often has a lower interest rate and a higher bidrag.
EXAMPLE_RATES: Mapping[LoanType, LoanRates] = {
    LoanType.FIXED: _rates("4", "0.6", "0.9"),
    LoanType.F5: _rates("3", "0.8", "1.1"),
    LoanType.F3: _rates("2.8", "0.9", "1.2"),
    LoanType.F1: _rates("2.5", "1", "1.3"),
    LoanType.DESTR: _rates("2.3", "1", "1.3"),
    LoanType.CIBOR: _rates("2.4", "1", "1.3"),
}


class LoanTerms(Frozen):
    """The loan that counts for one search. Rates are in percent per year."""

    type: LoanType = LoanType.FIXED
    term_years: int = 30
    interest_only_years: int = 0  # at the start of the mortgage. The bank loan always repays.
    rates: LoanRates = EXAMPLE_RATES[LoanType.FIXED]
    bank_interest_rate: Decimal = Decimal("5.5")
    bank_term_years: int = 20
    tax_rate: Decimal = Decimal("33.6")  # the tax value of interest and bidrag up to the yearly limit
    # Whose limit counts. A couple has twice the limit of one person.
    tax_deduction: Literal["one_person", "couple"] = "couple"


class LoanSettings(Frozen):
    """The loan that a search uses when it changes nothing, and the rates of each type."""

    type: LoanType = LoanType.FIXED
    term_years: int = 30
    interest_only_years: int = 0
    rates: Mapping[LoanType, LoanRates] = EXAMPLE_RATES
    bank_interest_rate: Decimal = Decimal("5.5")
    bank_term_years: int = 20
    tax_rate: Decimal = Decimal("33.6")
    tax_deduction: Literal["one_person", "couple"] = "couple"

    @model_validator(mode="before")
    @classmethod
    def _read(cls, data: Any) -> Any:
        """Fills each type that the file leaves out with the examples. A type that the file gives comes from
        the settings, unless the file names another source.

        A settings file from before the loan types had one rate, at the top of `[loan]`. It counts for the
        type that the file names.
        """
        if not isinstance(data, dict):
            return data
        data = dict(data)
        given = {LoanType(key): dict(value) for key, value in data.pop("rates", {}).items()}
        old = {
            new: data.pop(key)
            for key, new in [
                ("interest_rate", "interest_rate"),
                ("contribution_rate", "contribution_rate"),
                ("interest_rate_entered", "entered"),
            ]
            if key in data
        }
        if old:
            own = LoanType(data.get("type", LoanType.FIXED))
            given[own] = old | given.get(own, {})
        entered = {"source": SETTINGS, "entered": None}
        data["rates"] = {
            loan_type: example.model_dump() | (entered | given[loan_type] if loan_type in given else {})
            for loan_type, example in EXAMPLE_RATES.items()
        }
        return data

    def rates_of(self, loan_type: LoanType) -> LoanRates:
        return self.rates[loan_type]

    def terms(self, choice: LoanChoice, source: RateSource | None = None) -> LoanTerms:
        """The loan of a search: these settings with what the search chose instead.

        `source` gives the rates, and these settings when it is None. A rate that the search entered wins.
        """
        loan_type = choice.type or self.type
        rates = (source or self).rates_of(loan_type)
        if choice.interest_rate is not None:
            update = {"interest_rate": choice.interest_rate, "entered": choice.interest_rate_entered}
            rates = rates.model_copy(update=update | {"source": SEARCH})
        chosen = choice.model_dump(
            exclude_none=True, include={"term_years", "interest_only_years", "tax_rate"}
        )
        common = self.model_dump(exclude={"rates", "type"}) | chosen
        # The calculator needs a year of repayment at least. The editor says so.
        common["interest_only_years"] = min(common["interest_only_years"], common["term_years"] - 1)
        return LoanTerms(**common, type=loan_type, rates=rates)


class Cost(NamedTuple):
    label: Sentence
    amount: Decimal


class Financing(NamedTuple):
    costs: list[Cost]
    mortgage: Decimal
    bank_loan: Decimal
    payment: Decimal  # per month, after tax, in the first year
    mortgage_share: Decimal  # the most that a mortgage may cover, as a part of the price
    # Per month, after tax, once the interest-only years end. None without them, or without a mortgage.
    payment_after: Decimal | None = None

    @property
    def loan(self) -> Decimal:
        return self.mortgage + self.bank_loan


def finance(
    home_type: HomeType, price: Decimal, cash: Decimal, terms: LoanTerms, rates: PurchaseRates
) -> Financing:
    """The loan is price plus purchase costs minus cash. Some costs depend on the loan, so we solve for it."""
    share = MORTGAGE_SHARES[home_type]
    costs = [Cost(sentence(TextKey.PART_LAWYER), rates.lawyer)]
    if home_type is not HomeType.COOPERATIVE_HOME:  # The buyer of a share gets no deed.
        deed_tax = rates.deed_tax_fixed + price * rates.deed_tax_rate / _HUNDRED
        costs.insert(0, Cost(sentence(TextKey.PART_DEED), deed_tax))
    if home_type.has_building:
        costs.append(Cost(sentence(TextKey.PART_SURVEY), rates.survey))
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
            sentence(TextKey.PART_LOANS),
            registrations * rates.mortgage_tax_fixed + (mortgage + bank_loan) * tax,
        ),
        Cost(sentence(TextKey.PART_LOAN_FEES), fees),
    ]
    if mortgage:
        costs.append(Cost(sentence(TextKey.PART_TRADING), mortgage * trading))
    per_krone = _payment_per_krone(terms)
    is_interest_only = terms.interest_only_years > 0
    bank = bank_loan * per_krone.bank_loan
    payment = mortgage * per_krone.mortgage + bank
    payment -= _yearly_tax_value(mortgage, bank_loan, terms, is_interest_only=is_interest_only) / _MONTHS
    after = None
    if per_krone.mortgage_after is not None and mortgage:
        after = mortgage * per_krone.mortgage_after + bank
        after -= _yearly_tax_value(mortgage, bank_loan, terms, is_interest_only=False) / _MONTHS
    return Financing(costs, mortgage, bank_loan, payment, share, after)


def _yearly_tax_value(
    mortgage: Decimal, bank_loan: Decimal, terms: LoanTerms, *, is_interest_only: bool
) -> Decimal:
    """What the interest and bidrag of both loans save in tax, at the rate of the first month.

    Above a yearly limit the tax value is lower. The limit counts for both loans together, so this part does
    not grow in step with the loan. When the interest-only years end, the debt is still the same, so only the
    bidrag changes.
    """
    rates = terms.rates
    deductible = (
        mortgage * (rates.interest_rate + rates.contribution(is_interest_only=is_interest_only)) / _HUNDRED
    )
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
    mortgage_after: Decimal | None  # once the interest-only years end. None without them.


@lru_cache(maxsize=256)
def _payment_per_krone(terms: LoanTerms) -> _PerKrone:
    """Monthly payment before tax for each krone of debt.

    A payment before tax grows in step with its loan, so one call to the calculator serves all homes. Without
    this, a new budget would need one call per home, and the list would not keep up with the user. The
    calculator rounds each loan up to whole thousands, and we do not. The difference is at most about 10 kr.
    per month.

    A fixed-rate loan pays out a little less than its debt, because the calculator subtracts a kursfradrag.
    Our trading rate has that cost already. So we divide by the debt, and not by the amount that we ask for.

    The calculator has one bidrag for a loan. After the interest-only years we pay the lower one, on the debt
    that is still the same.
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
    after = mortgage.monthly_ydelse_with_afdrag_before_tax
    lower_bidrag = (terms.rates.interest_only_contribution_rate - terms.rates.contribution_rate) / _HUNDRED
    return _PerKrone(
        mortgage.monthly_ydelse_before_tax / mortgage.hovedstol,
        bank_loan.monthly_ydelse_before_tax / bank_loan.hovedstol,
        None if after is None else after / mortgage.hovedstol - lower_bidrag / _MONTHS,
    )


def loan_specs(terms: LoanTerms, mortgage_share: Decimal) -> list[LoanSpec]:
    """The mortgage and the bank loan in the calculator's own terms.

    Both loans have a payment each month, as our costs are per month.
    Purchase costs are already in the amount that we borrow, so the loans have no issue costs here.
    A short rate is the reference rate plus a margin. We know only the sum, so the margin is 0.
    """
    rate = terms.rates.interest_rate / _HUNDRED
    is_interest_only = terms.interest_only_years > 0
    given_rate = {"reference_rate": rate, "margin": _ZERO} if terms.type in _SHORT_RATES else {"rate": rate}
    return [
        LoanSpec(
            component=LoanComponent.REALKREDIT,
            loan_type=CalculatorLoanType(terms.type),
            **given_rate,
            maturity_years=Decimal(terms.term_years),
            bidragssats=terms.rates.contribution(is_interest_only=is_interest_only) / _HUNDRED,
            interest_only_years=terms.interest_only_years,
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
