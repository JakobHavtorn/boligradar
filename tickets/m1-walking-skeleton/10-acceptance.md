# 10: Accept the milestone with two real searches

**What to build:** Proof that the milestone's "Done when" list holds, with two very different real searches, and a list of what to improve.

**Blocked by:** 06, 08, 09

**Status:** done

- [x] Two searches with different regions, limits and budgets run side by side
- [x] Each item under "Done when" in the PRD is checked, with the result in the PR
- [x] For two homes, the stored values are compared with the listing pages
- [x] For two homes, the loan payment is compared with a public calculator
- [x] The share of homes with a known owner cost is measured, because it decides how urgent the tax estimate is
- [x] An automatic end-to-end test covers the same path with invented data
- [x] The PR contains no real addresses, budgets or listings

The ticket first asked for ten homes and three loans. The household stopped after two of each, because the loans matched and the remaining faults were known.

## Result

Measured on 26 December 2026, with two searches in different parts of the country.

| "Done when" | Result |
|---|---|
| Two different searches side by side | Yes, with different regions, home types, budgets and loans |
| Re-rank without a request to danbolig | Yes. The search reads the local database only |
| Set up a search and open a home without a mouse | Covered by automatic tests. Nobody in the household tried the whole path by keyboard |
| Every number shows its origin, every estimate is marked | Yes |
| Missing data is never shown as "no" | Yes. An unknown value also says why it is unknown |

- **Owner cost:** known for 8 of 99 homes for sale (8%). danbolig states it for 8 of its 9 own homes, and for none of the 90 from other agents.
- **Loan after tax:** 0.9% and 0.2% above Nykredit's calculator. Part of the match is luck, because the differences below cancel out.
- **Stored values:** no difference in the two homes. This sample is too small to find rare faults.

## What to improve

1. Find the owner cost for homes from other agents: read the agents' own pages, or estimate the taxes.
2. Add the bond price (kurs) to the loan. Below 100, the buyer borrows more than the home costs. At 95.65 that is 4.5% more.
3. Use the tax rule with a limit, and deduct bidrag. The calculator gets both in dk-mortgage-calculator#41.
4. Use a rate that fits the loan type. Today, a search with an F1 loan uses the default rate until the user enters another one.
5. Check the default bidrag of 0.6%. Nykredit used 0.45% in one example.
