# 04: Estimate the heating cost

**What to build:** The monthly cost has a line for heating, with the way it was calculated.

**Blocked by:** m3-03

**Status:** needs-detail

```text
heated area (BBR, or else the listing)
x use per m2 per year, from the energy label
x price per kWh for the kind of heating
+ fixed fee per year
```

- The energy label gives a range of use per m², which depends on the area. The label describes the building with normal use, and not what a family really uses. So this is an estimate, and the page says so.
- The kind of heating is in BBR: district heating, heat pump, gas, oil, electricity or solid fuel. BBR can be behind when an owner has changed it.
- [Forsyningstilsynet](https://forsyningstilsynet.dk) publishes the prices of all district heating companies, as files. We have not checked how to match a home with a company. The heat supply areas in Plandata may tell.

**To decide with the user, with numbers from real homes:**

1. One price for each kind of heating in the settings, or the price of the local district heating company?
2. What to use for a home without an energy label: an assumption from its build year, or "unknown"?
3. Does the cost include hot water and the electricity of a heat pump only, or also normal household electricity? Proposal: only heating and hot water.

Then:

- [ ] Each rate has its source and date beside it in the settings, as the maintenance rates do
- [ ] The page shows each step. It names what is an assumption
- [ ] The comparable total no longer says "without heating" for a home that has the estimate
- [ ] A home without enough facts has an unknown heating cost, and never zero
- [ ] Budgets in saved searches still mean the same, or the page tells the user what changed. All totals rise when heating counts
- [ ] The result is compared with known bills or with examples from an official source, for at least 5 homes
