# Milestone 6: holiday homes, cooperative homes and plots

## Goal

A search can ask for three more home types. Each has its own loan, costs and fair price, and the page never shows a number that would be wrong for the type.

Alerts were a part of this milestone. They are milestone 7 now, because they need a mail service and a computer that stays on. The home types need neither.

## The three types

"Holiday homes, cooperative homes and plots" in `SPEC.md` has the rules for loan, costs and price. In short:

- **Holiday home (fritidsbolig):** a house with a lower mortgage limit. People may not live there all year.
- **Cooperative home (andelsbolig):** the buyer gets a share in an association and the right to use a home. It has a bank loan, a monthly fee and a technical price.
- **Plot (byggegrund):** land without a building. Most fields do not apply. It can be for a home all year or for a holiday home.

## In scope

- The three types in the index of danbolig and home, and on the pages of all agents that Boligradar reads
- Loan, purchase costs, monthly cost and fair price for each type
- Fields that say "does not apply" where a type cannot have a value
- The types in the editor, the list, the groups, the comparison, the page of a home, the invented homes and the assistant

## Out of scope

- Farms (landejendom), allotment gardens (kolonihave), homes for rent, and projects that are not built
- The cost of building a house on a plot
- The accounts of an association. The user can add them as a document (milestone 5)
- Two indexes that disagree on whether a home is a holiday home. The type of the first listing counts, as it does for houses and terraced houses now
- Income from letting a holiday home
- Alerts

## Done when

- A search that names no type gives the same homes as before.
- A search for each type finds its homes at both indexes, with no home of another type.
- The loan of each type stays under its limit, and the page names the limit.
- No page shows a maintenance or heating estimate for a plot, or a mortgage for a cooperative home.
- A price per m² is compared with homes of the same type only.

## What we tried

Measured on 28 December 2026, with about 30 requests in all:

| Question | Answer |
|---|---|
| How many are for sale at home? | 4,017 holiday homes, 2,688 plots for all year, 461 plots for holiday homes and 380 cooperative homes |
| Do the indexes mark the types? | Yes, both. danbolig also has combined types, such as "Villa / Fritidsbolig" |
| Do the pages state the fee of a cooperative home? | Yes, in the same field as the owner cost of a house |
| Do they state the technical price? | Yes: danbolig, home, Nybolig, EDC and LokalBolig. danbolig, Nybolig and EDC have other labels for the price and the fee than on the page of a house |
| What do the other agents sell of these types? | Gravelstone sells cooperative homes, and Lilienhoff, &Living and Nonbo & Eland sell holiday homes. We have not seen the types at Estate, Byens Bolig and RealMæglerne |
| Do indexes write a missing value as 0? | home does, for the area and the rooms of a plot, and for the technical price of other types |
