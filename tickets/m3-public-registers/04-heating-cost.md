# 04: Estimate the heating cost

**What to build:** The monthly cost has a line for heating, with the way it was calculated.

**Blocked by:** m3-03

**Status:** done

```text
heated area (BBR, or else the listing)
x use per m2 per year, from the energy label
x price per kWh for the kind of heating
+ fixed fee per year
```

- The energy label gives a range of use per m², which depends on the area. The label describes the building with normal use, and not what a family really uses. So this is an estimate, and the page says so.
- The kind of heating is in BBR: district heating, heat pump, gas, oil, electricity or solid fuel. BBR can be behind when an owner has changed it.
- [Forsyningstilsynet](https://forsyningstilsynet.dk) publishes the prices of all district heating companies, as files. We have not checked how to match a home with a company. The heat supply areas in Plandata may tell.

**Decided by the user on 28 December 2026:**

1. One price for each kind of heating, in the settings. The price of the local district heating company can come later.
2. A home without an energy label gets an estimate from its build year, clearly marked as an assumption.
3. The cost has heating and hot water, with the electricity that a heat pump uses for them. Normal household electricity is not in it.

Then:

- [x] Each rate has its source and date beside it in the settings, as the maintenance rates do
- [x] The page shows each step. It names what is an assumption
- [x] The comparable total no longer says "without heating" for a home that has the estimate
- [x] A home without enough facts has an unknown heating cost, and never zero
- [x] Budgets in saved searches still mean the same, or the page tells the user what changed. All totals rise when heating counts
- [x] The result is compared with known bills or with examples from an official source, for at least 5 homes

Decided while building:

- **The use per m² is measured use, and not the range of the label.** SBi compared the two for 135,000 houses. Homes with label G used 182 kWh per m², and the label says 349. Homes with label A used more than the label says. The range of the label would double the bill of a poor home.
- **"Count heating" is a tick in the budget of each search.** It is on in a new search. Migration 0016 turns it off in a saved search that uses the monthly cost, so its budget and wishes mean the same as before.
- A kind of heating without a price, such as "Other heating", gives an unknown cost.
- The area is the living area. A heated basement is not in it.

Compared with sources that the rates do not come from:

| Source | Source says | Estimate |
|---|---:|---:|
| Apartments in Copenhagen from 1898, label D, 1,055 m², 2015 | 55 MWh | 105 MWh |
| Apartments in Gentofte from 1898, label D, 2,944 m², 2017 | 310 MWh | 292 MWh |
| Apartments from 1949, label D, 7,195 m², 2008 | 889 MWh | 714 MWh |
| All three together | 1,255 MWh | 1,111 MWh |
| Gas for 13.4 MWh in 2026, from Dansk Fjernvarme in March | 18,100 kr. | 15,142 kr. |

The first three are the reported use in public energy label reports, for a normal year where the report gives it. One home can differ by half from the estimate. Reports keep the use of a single house private, so we could not compare one. The tests compare the rates with 12 official examples.
