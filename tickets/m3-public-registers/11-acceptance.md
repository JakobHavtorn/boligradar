# 11: Accept the milestone

**What to build:** Proof that the milestone does what the PRD says, on real homes.

**Blocked by:** m3-02, m3-04, m3-06, m3-07, m3-08, m3-09. It does not wait for m3-10

**Status:** done

- [x] Each item under "Done when" in the PRD is checked, with the result in this ticket
- [x] For each register: the share of homes that are found, not found and not checked
- [x] The share of homes with a complete monthly cost, before and after
- [x] For 10 homes, the stored values are compared with the registers, without our own code. A person must still look at the official pages, see below
- [x] Each register fails once on purpose. Collecting still works, and nothing shows as "no risk"
- [x] The automatic end-to-end test covers a home with register data, a warning and an earlier sale, with invented data
- [x] The PR contains no real addresses, prices, budgets or keys

## Result

Measured on 28 December 2026, on a copy of a real database with 107 houses for sale. All registers started without an answer, and the first round took 8.5 minutes. The database has no apartments for sale at the moment, so only the tests cover them.

| "Done when" | Result |
|---|---|
| Every home has an answer from each register | Yes. All 9 registers answered for all 107 homes. The building register lacks 5 homes, and the valuation register 1 |
| The page shows register values beside those of the listing when they differ | Yes, with the name of the register and the date |
| The monthly cost of a house includes heating, or says what is missing | Yes. 101 of 107 homes have a complete monthly cost. Before, none had one with heating |
| When a register does not answer, collecting still works | Yes. A test gives every register a broken network, a refusal, an error, another page and an empty answer. None of them takes it for an answer |
| Each value names its source and date, with the credit | Yes |
| At least 10 homes are compared with the official pages | In part. See below |

Without heating, the monthly cost is complete for 105 homes. It was 96 before the estimate of the owner cost.

The warnings: 20 homes have heavy noise, 15 can have asbestos in the roof, and 7 lie in a hollow where rain collects. None has registered soil contamination on its plot, a flood mark or an erosion mark.

**Stored values against the registers:** separate code asked the registers about 10 homes. The build year, the living area of the building, the kind of heating, the roof, the property number and the valuation were the same for all 10. The listings agree with the living area for 10 of 10, and with the build year for 9.

**What a person must still do:** open the official pages of a few homes and compare. OIS forbids code to do that. Copy the sales of one home from OIS too, because the reader of ticket 09 has never seen a real page.

## What to improve

1. **The first round is slow:** about 5 seconds for each home. The registers of Datafordeler ask for the same parcel and building again. One shared lookup for each home would help.
2. **Rates for 2028:** the property tax rates in `costs/owner_cost.py` hold for 2026 and 2027.
3. **Noise outside the large towns:** the map has only large roads there, so 11 homes have no road noise.
