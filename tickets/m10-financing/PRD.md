# Milestone 10: financing

## Goal

A search states how the household wants to finance a home. The monthly cost of each home then follows that choice, so the list, the limits and the score fit the household's own view of risk.

## Why a milestone of its own

The user asked for it on 31 December 2026. The loan came in `m1-05`, and the loan of each home type in `m6-02`. Both milestones are finished, and a finished milestone stays finished.

## Today

- A search chooses one loan type: fixed rate, F1, F3 or F5. It can also change the term, the interest rate and the tax rate. The settings hold the defaults.
- One bidrag rate in the settings counts for every loan.
- No loan has an interest-only period (afdragsfrihed).
- The calculator (`dk-mortgage-calculator` v0.2.0, package `boligregner`) also knows CIBOR, DESTR, CITA and T-lån, and an interest-only period (`interest_only_years`). Boligradar uses none of them.

## In scope

- More loan types: short variable rates (DESTR, and CIBOR while banks offer it), beside fixed rate, F1, F3 and F5
- An interest-only period for each type, with its number of years
- The bidrag rate and the interest rate of each type, with and without an interest-only period
- The monthly cost before and after the interest-only years, on the page of a home

## Out of scope

| Left out | Reason |
|---|---|
| Live rates from the mortgage banks | The user is building them in the calculator. This milestone gets the rates through one interface, so that live rates can plug in later. Until then, the user enters the rates |
| Advice on which loan to choose | Boligradar shows what a choice costs. It does not recommend one |
| T-lån and CITA | The user did not ask for them. The calculator has them, so a later ticket is small |

## Done when

- The user chooses DESTR with an interest-only period of 10 years in a search, and the list re-ranks by the lower monthly cost.
- The page of a home says how much the cost a month rises when the interest-only years end.
- A rate that the user did not enter shows the date of its default, as the interest rate does today.

## Tickets

```mermaid
flowchart LR
    t1["01 Loan types and interest-only periods"]
```
