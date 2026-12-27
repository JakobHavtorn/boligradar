# 08: Show the public valuation, and estimate the tax

**What to build:** The page of a home shows its public valuations. A home without an owner cost gets an estimate, so that its monthly cost is known.

**Blocked by:** m3-01

**Status:** ready-for-agent

The source is Ejendomsvurdering (VUR) on Datafordeler. On a local copy of 28 December 2026, 6 of 106 homes lack the owner cost. So the check of the stated cost can be worth more than the estimate.

- [ ] The newest valuation of the property and of the land, with year. A preliminary valuation is marked as such
- [ ] The national tax rates and limits of the year, and the land tax rate of the municipality, each with an official source and date. The secondary sources disagree, so check them against skat.dk
- [ ] An estimate of property value tax and land tax, with each step
- [ ] For a home without an owner cost: the taxes, plus an estimate of the insurance. The page marks it as an estimate, and the list shows that too
- [ ] For a home with an owner cost: a note when the taxes alone are far from it. The old owner can have a discount that a buyer does not get
- [ ] An apartment without an owner cost stays unknown, because we do not know the fee of its association
