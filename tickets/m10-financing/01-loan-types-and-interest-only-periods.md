# 01: Loan types and interest-only periods

**What to build:** A search chooses its loan from more types, each with or without an interest-only period (afdragsfrihed). The monthly cost, the budget limits and the score use that loan. The calculator already does the math. This ticket passes the choice to it, and holds the rates that each choice needs.

**Blocked by:** None

**Status:** done

## Decisions

The user answered the open questions on PR #149, on 31 December 2026.

1. **One loan for each search.** To compare loans, the user copies the search. A later ticket can show two loans side by side on the page of a home.
2. **The cost during the interest-only years counts** for limits and the score, because the household pays that first. The page always shows both, and the budget says which one counts.
3. **An interest rate and a bidrag rate for each type,** and a bidrag rate with an interest-only period. The settings hold them, each with its date, and a search can change the rate of its own type. Live rates follow: the user is building them in the calculator. So a rate comes through one seam that can later ask the calculator, and each rate names where it came from.
4. **DESTR, and CIBOR only while a bank still offers it.** Checked on 31 December 2026: Nykredit issued new Cibor6 series in December 2026, so CIBOR stays. CITA ended on 1 January 2026.

## Acceptance criteria

- [x] `LoanType` in `model` has the short rates of decision 4, beside fixed rate, F1, F3 and F5
- [x] `LoanChoice` has the years of the interest-only period: 0 means none. The calculator gets them as `interest_only_years`
- [x] The settings hold an interest rate and a bidrag rate for each type, and a bidrag rate with an interest-only period. Each names its source and the date it was entered
- [x] One interface gives the rates of a loan. Today it reads the settings and the search. A later source, such as live rates of the calculator, plugs in there without a change elsewhere. The page names the source and the date of each rate that it shows
- [x] Boligradar checks the choice against the rules of Finans Danmark for interest-only periods: the most years, and the share of the price that a loan with an interest-only period may cover for each type. Finans Danmark gives 10 years for a home and a holiday home, and no share within those years. The rule of 2018 on debt above four times the income cannot be checked without the income, and the spec says so. The editor says why a choice cannot be made. The spec names the source and the date it was read
- [x] The budget in the search editor offers each type, and an interest-only period with its years. The labels are in English and Danish
- [x] The monthly cost, the budget limits and the score follow decision 2
- [x] The page of a home shows the payment during and after the interest-only years, and the year that it changes
- [x] A test compares the payment of each type, with and without an interest-only period, with the calculator
- [x] A search that was stored before this ticket keeps its loan and gets no interest-only period
- [x] The spec ("The mortgage calculator" and "Budget") and the glossary describe the new choices
