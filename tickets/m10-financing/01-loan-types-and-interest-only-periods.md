# 01: Loan types and interest-only periods

**What to build:** A search chooses its loan from more types, each with or without an interest-only period (afdragsfrihed). The monthly cost, the budget limits and the score use that loan. The calculator already does the math. This ticket passes the choice to it, and holds the rates that each choice needs.

**Blocked by:** None

**Status:** needs-detail

## Open questions

Answer these first. Each has the choice that we suggest.

1. **One loan or several for each search?** "The types of loan wanted" can mean one loan, or several that the page compares. Suggestion: one loan for each search in this ticket. To compare, the user copies the search. A later ticket can show two loans side by side on the page of a home.
2. **Which monthly cost counts with an interest-only period?** The cost during the interest-only years is lower than after them. Suggestion: limits and the score use the cost during the interest-only years, because the household pays that first. The page always shows both, and the budget says which one counts.
3. **Rates for each type:** the user enters an interest rate and a bidrag rate for each type in the settings. A search can change the rate of its own type. Suggestion: yes, with the date of each rate, as today.
4. **Which short rate:** DESTR replaces CIBOR. Suggestion: offer DESTR, and CIBOR only while a bank still offers it. Check this before building.

## Acceptance criteria

- [ ] `LoanType` in `model` has the short rates that the answer to question 4 names, beside fixed rate, F1, F3 and F5
- [ ] `LoanChoice` has the years of the interest-only period: 0 means none. The calculator gets them as `interest_only_years`
- [ ] The settings hold an interest rate and a bidrag rate for each type, and a bidrag rate with an interest-only period. Each names its source and the date it was entered
- [ ] Boligradar checks the choice against the rules of Finans Danmark for interest-only periods: the most years, and the share of the price that a loan with an interest-only period may cover for each type. The editor says why a choice cannot be made. The spec names the source and the date it was read
- [ ] The budget in the search editor offers each type, and an interest-only period with its years. The labels are in English and Danish
- [ ] The monthly cost, the budget limits and the score follow question 2
- [ ] The page of a home shows the payment during and after the interest-only years, and the year that it changes
- [ ] A test compares the payment of each type, with and without an interest-only period, with the calculator
- [ ] A search that was stored before this ticket keeps its loan and gets no interest-only period
- [ ] The spec ("The mortgage calculator" and "Budget") and the glossary describe the new choices
