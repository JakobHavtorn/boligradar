# 08: Show the public valuation, and estimate the tax

**What to build:** The page of a home shows its public valuations. A home without an owner cost gets an estimate, so that its monthly cost is known.

**Blocked by:** m3-01

**Status:** done

The source is Ejendomsvurdering (VUR) on Datafordeler. On a local copy of 28 December 2026, 6 of 106 homes lack the owner cost. So the check of the stated cost can be worth more than the estimate.

- [x] The newest valuation of the property and of the land, with year. A preliminary valuation is marked as such
- [x] The national tax rates and limits of the year, and the land tax rate of the municipality, each with an official source and date. The secondary sources disagree, so check them against skat.dk
- [x] An estimate of property value tax and land tax, with each step
- [x] For a home without an owner cost: the taxes, plus an estimate of the insurance. The page marks it as an estimate, and the list shows that too
- [x] For a home with an owner cost: a note when the taxes alone are far from it. The old owner can have a discount that a buyer does not get
- [x] An apartment without an owner cost stays unknown, because we do not know the fee of its association

Found while building:

- The rates come from [Skatteministeriet](https://svmn.dk/tal-og-metode/satser/satser-og-beloebsgraenser-i-lovgivningen/ejendomsskatteloven), page of 27 August 2026. For 2026 and 2027: 5,1 per mille up to 9.007.000 kr. and 14 per mille above, of 80% of the property value. The land tax is of 80% of the land value too. The private sites with 9,4 million kr. are wrong.
- The rate of each municipality comes from the open table [EJDSK2](https://www.statistikbanken.dk/EJDSK2) of Danmarks Statistik, so it stays current.
- The register has final valuations only, also those that were moved to the prices of 2024. Preliminary ones are at [Vurderingsportalen](https://www.vurderingsportalen.dk), and the page links to it. So nothing is ever marked as preliminary.
- The insurance is the middle of the prices in a test of Forbrugerrådet Tænk. "Refuse and other fixed costs" is our assumption. Both are in the settings.
- On a copy of a real database: 98 of 107 homes get an estimate. 89 of them have a stated owner cost too. For those, the median gap is 4%, and 62 are within 10%. 11 homes lack the owner cost, and 9 of them get the estimate.
- A house on the land of another gets no estimate, because we do not know the rent of the land.
