# Milestone 2: map and more sources

## Goal

A person in the household sees the homes on a map, draws a region with the lasso, and compares groups of homes. Most homes have facts from the selling agent's own page. A second index shows which homes the first one misses.

## In scope

- Facts from the pages of home and Nybolig, found through danbolig's index
- An address ID and coordinates for each home, from the official address service
- home as the second index, and listings from several sources combined into one home
- The map as the main view, and a small map on the house page
- Regions drawn with the lasso
- Grouping, the compare view, and price per m² against similar homes nearby
- Apartments
- EDC, LokalBolig and Estate

## Out of scope

Public registers other than addresses, tax and heating estimates, travel, places, extraction, alerts, and the other home types.

The loan improvements from the acceptance of milestone 1 are also out of scope and have no ticket yet: the bond price (kurs), a rate for each loan type, and the default bidrag.

## Done when

- Every home with a found address is on the map, and the page counts the homes that are not.
- A region drawn with the lasso collects and ranks its homes like a region of postcodes.
- A home that two indexes show appears once, with links to all its listings.
- The page says how many homes each index has in a region, and how many only one of them has.
- When one index fails, the other still finds homes, and no home becomes "gone" for that reason.
- The share of homes with a known owner cost is measured again. It was 8% in milestone 1.
- An apartment has a monthly cost and a score that suit an apartment.

## Order and reasons

- **Pages before addresses:** danbolig's case number already names the page at home and Nybolig, so 02 and 03 need no address matching. They also fill the largest gap from milestone 1, the owner cost.
- **Addresses before the map:** danbolig's result list has no coordinates. In one real collection, 9 of 99 homes had them, and these were danbolig's own.
- **Addresses before the second index:** without address IDs, one home from two indexes looks like two homes.
- **EDC, LokalBolig and Estate last:** the indexes already show their homes, and these pages add the facts. EDC is off until the user switches it on, because its terms restrict automated use.

Ticket 08 is ready. Ticket 11 gets its details when the others are done.

## Tickets

```mermaid
flowchart LR
    t1["01 Partial pages"] --> t2["02 home's pages"]
    t2 --> t3["03 Nybolig's pages"]
    t1 --> t4["04 Addresses"]
    t2 --> t5["05 Second index"]
    t4 --> t5
    t4 --> t6["06 Map"]
    t6 --> t7["07 Lasso"]
    t6 --> t8["08 Group and compare"]
    t5 --> t9["09 Apartments"]
    t5 --> t10["10 EDC's pages"]
    t5 --> t12["12 LokalBolig's pages"]
    t5 --> t13["13 Estate's pages"]
    t3 --> t11["11 Acceptance"]
    t7 --> t11
    t8 --> t11
    t9 --> t11
    t10 --> t11
    t12 --> t11
    t13 --> t11
    t14["14 Vary the pause"]
    t15["15 Collect at start after 6 hours"]
```

02 and 04 can run at the same time. After them, 03, 05 and 06 can. 14 and 15 came after acceptance, and can start at any time.
