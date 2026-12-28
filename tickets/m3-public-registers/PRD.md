# Milestone 3: public registers

## Goal

A person in the household sees what the public registers say about a home: its buildings, its heating cost, the plans for the area, and the risks. Earlier sales of the home stand beside its asking price.

## In scope

- A client for Datafordeler, with one key for buildings, properties and valuations
- Buildings: basement, attic, heating, roof material, garages and registered areas
- A heating cost, so that the monthly cost no longer lacks a part
- Local plans, protected buildings and flood risk
- Soil contamination
- Noise from roads, railways and airports
- Public valuations, and a tax estimate where the owner cost is missing
- Earlier sales, entered by hand, and from the ownership register if we get access

## Out of scope

| Left out | Reason |
|---|---|
| Holiday homes | Moved to milestone 6, with the other home types |
| Radon, fibre, power lines, wind turbines | We have not checked a source |
| Room for solar panels, slope, high groundwater | They need another kind of source or a model. No ticket yet |
| Automatic lookups at OIS | Its [terms](https://www.ois.dk/om-ois) allow only single lookups by hand |
| Names and addresses of owners | We never request them |

## Done when

- Every home that a search asks for has an answer from each register: found, not found, or not checked. The page never shows "not checked" as "no risk".
- The page shows register values beside the values of the listing when they differ.
- The monthly cost of a house includes heating, with the reason. When it cannot, the page says what is missing.
- When a register does not answer, collecting homes still works.
- Each value names its source and date, with the credit that the licence asks for.
- For at least 10 homes, somebody has compared the stored values with the official pages.

## Order and reasons

- **Datafordeler first:** three tickets need its key, and earlier sales need its property number for the link to OIS.
- **Heating right after buildings:** no home has a heating cost, but only a few lack the owner cost. So heating improves the monthly cost most, and the tax estimate can wait.
- **Plans, soil and noise need no key:** they need only the coordinates that we have. They can start at any time, also before the key exists.
- **The ownership register last:** it needs an approval that we do not control. Nothing waits for it.

## Tickets

```mermaid
flowchart LR
    t1["01 Datafordeler"] --> t2["02 Addresses with one key"]
    t1 --> t3["03 Buildings"]
    t3 --> t4["04 Heating cost"]
    t5["05 Plans and flood"]
    t6["06 Soil"]
    t7["07 Noise"]
    t5 --> t6
    t5 --> t7
    t1 --> t8["08 Valuation and tax"]
    t1 --> t9["09 Earlier sales by hand"]
    t9 --> t10["10 Earlier sales from the register"]
    t12["12 Company for the ownership register"] --> t10
    t1 --> t13["13 Keys page"]
    t2 --> t11["11 Acceptance"]
    t4 --> t11
    t6 --> t11
    t7 --> t11
    t8 --> t11
    t9 --> t11
```

01 and 05 can start at the same time. Acceptance does not wait for 10, 12 and 13.

## What the user must do

1. Create the key for ticket 01. A private MitID is enough.
2. Decide whether to apply for the ownership register, for ticket 10. That needs a company and MitID Erhverv.
