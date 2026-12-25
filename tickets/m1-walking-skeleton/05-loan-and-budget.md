# 05: Calculate the loan and apply the budget

**What to build:** The user enters a budget in a search: cash, and optional limits on price, loan and monthly cost. Each home shows its loan and its monthly payment after tax, and the budget rules out homes over a limit.

**Blocked by:** 03

**Status:** ready-for-agent

- [ ] `dk-mortgage-calculator` is a dependency pinned to a commit, called as a library
- [ ] The loan is price plus purchase costs minus cash, and the parts of the purchase costs are visible
- [ ] The rates for purchase costs come from an official source, named in the settings file
- [ ] Loan type, term, interest rate and tax rate have defaults in the settings, and a search can override them
- [ ] The page states the interest rate and the date it was entered
- [ ] The monthly cost is loan payment plus owner cost plus maintenance. Missing parts are listed as unknown, and `if_unknown` applies to the limit
- [ ] Until ticket 04 is done, maintenance counts as unknown
- [ ] Any combination of limits works, including none
- [ ] A home over a limit shows which limit, and by how much
- [ ] Enough cash to buy without a loan gives a payment of zero
- [ ] The budget is its own section in the search editor, with the same boxes, fields and handles as the limits
- [ ] A changed budget updates several thousand homes in a few seconds. Measure it, and record the result in the PR
- [ ] Budgets are never logged
