# Milestone 1: walking skeleton

## Goal

A person in the household creates a search on the web page, and sees real houses and terraced houses for sale, ranked, with a monthly cost for each. No model and no map.

## In scope

- One source, danbolig, as index and detail source
- Regions by postcode and municipality
- Hard limits, wishes, budget, score with unknown share
- Monthly cost: loan, owner cost, maintenance
- List, house page, and "new since last visit"

## Out of scope

Map and lasso, other sources, combining listings, public registers, travel, extraction, alerts, and the other home types.

## Done when

- Two very different searches work side by side, for example a terraced house near Aarhus and a house in rural Funen.
- Changing a limit, a weight or the budget re-ranks the list without a request to danbolig.
- Every number on the house page shows where it comes from, and every estimate is marked.
- A home with missing data is never shown as if the answer were "no".

## Known gaps in this milestone

- Homes from other agents have basic fields and a link only. Their owner cost is unknown until milestone 3 adds the tax estimate, so their monthly cost shows a known part and an unknown part.
- Heating is unknown for every home.

## Tickets

```mermaid
flowchart LR
    t1["01 Skeleton"] --> t2["02 Collect"]
    t1 --> t3["03 Searches"]
    t1 --> t4["04 Maintenance"]
    t3 --> t5["05 Loan and budget"]
    t3 --> t6["06 Score"]
    t2 --> t7["07 Collect from the page"]
    t3 --> t7
    t2 --> t8["08 House page"]
    t4 --> t8
    t5 --> t8
    t7 --> t9["09 New since last visit"]
    t6 --> t10["10 Acceptance"]
    t8 --> t10
    t9 --> t10
```

After 01, three agents can work at once.
