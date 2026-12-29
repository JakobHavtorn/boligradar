# 02: Loan, costs and fair price for each type

**What to build:** The rules of the table in `SPEC.md`, for each type.

**Blocked by:** 01. Both go into one PR, because a stored home of a new type without its costs breaks every search.

**Status:** ready-for-agent

- [ ] The mortgage is at most 75% of a holiday home and 40% of a plot. A cooperative home has a bank loan only
- [ ] A cooperative home has no tax on the deed. It pays one registration and one bank fee, and no mortgage fee or trading of bonds. A plot has no survey
- [ ] The page names the limit that it used
- [ ] The monthly cost of a cooperative home has its fee, and no estimate of property taxes. The page calls the difference between technical price and price the net debt
- [ ] A holiday home has no heating estimate, and the page says why. Its monthly total is unknown while the search counts heating, so the page shows "at least"
- [ ] A plot has no maintenance, no heating and no insurance of a house. Its monthly total is unknown, because the house to build is missing
- [ ] The fair price compares a cooperative home by its technical price, a plot by its size, and each type with its own kind only. Plots for all year and for holiday homes are two kinds
- [ ] The change since the last sale uses the price index of the right type, or says that there is none
- [ ] Tests compare the payments with the calculator, and the limits of 40% and 0% with fixed examples
- [ ] A test assesses one home of every type
