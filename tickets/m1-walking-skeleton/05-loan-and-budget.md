# 05: Calculate the loan and apply the budget

**What to build:** The user enters a budget in a search: cash, and optional limits on loan and monthly cost. A price limit already exists under "Must have". Each home shows its loan and its monthly payment after tax, and the budget rules out homes over a limit.

**Blocked by:** 03

**Status:** done

- [x] `dk-mortgage-calculator` is a dependency pinned to a commit, called as a library
- [x] The loan is price plus purchase costs minus cash, and the parts of the purchase costs are visible
- [x] The rates for purchase costs come from an official source, named in the settings file
- [x] Loan type, term, interest rate and tax rate have defaults in the settings, and a search can override them
- [x] The page states the interest rate and the date it was entered
- [x] The monthly cost follows "Monthly cost" in the spec: loan payment plus owner cost plus maintenance, named "without heating"
- [x] A home without an owner cost has an unknown total, and the budget's `if_unknown` applies. If its known parts are over the limit, it is over the limit
- [x] Until ticket 04 is done, maintenance is left out of the total, and the total says so
- [x] Any combination of limits works, including none
- [x] A home over a limit shows which limit, and by how much
- [x] Enough cash to buy without a loan gives a payment of zero
- [x] The budget is its own section in the search editor, with the same boxes, fields and handles as the limits
- [x] A changed budget updates several thousand homes in a few seconds. Measure it, and record the result in the PR
- [x] Budgets are never logged
