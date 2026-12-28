# 06: Show soil contamination

**What to build:** The page of a home shows whether its plot is registered as contaminated, and what is registered nearby.

**Blocked by:** m3-05, for the shared client

**Status:** done

Checked on 28 December 2026: `https://jord.miljoeportal.dk/geo/wfs` answers without a key. It is DKJord of Danmarks Miljøportal. A notice of the portal speaks of new addresses for the service in 2026, so check the address before building.

| Layer | Means |
|---|---|
| `DKJord:View_V1Flader` | V1: there is a reason to suspect contamination |
| `DKJord:View_V2Flader` | V2: contamination is documented |
| `DKJord:View_NuanceringsFlader` | How serious the contamination is for a home |

- [x] The page says V1, V2 or not registered for the plot, with the case number and a link
- [x] The nuance F0, F1 or F2 stands beside V2 when there is one. Check the meaning of the codes with an official source
- [x] Registered areas within 100 m are listed, with their distance
- [x] V1 or V2 on the plot is a warning
- [x] "Not registered" is not "clean". The page says so
- [x] Many cities have classified whole areas as lightly contaminated. The layer `dai:omr_klassificering` may have them. If it does, show this as a fact, and not as a warning

Found while building:

- The address of the service still works. Nothing in its answers speaks of a new one.
- The regions explain the nuances: F0 is harmless for the use of house and garden, F1 is harmless with simple advice, and F2 can harm or needs a closer look ([Danske Regioner](https://www.regionh.dk/klima-og-miljoe/jordforurening/publikationer/Documents/30602%20Danske%20Regioner%20jordforurening%20boligpiece_tekstversion%20FINAL_TG.pdf)).
- A case can lie on the plot but not at the door. So the register compares the parcels too. One case can have an area for each parcel.
- 20 registered cases with an address in Aarhus: the register found all 20, on the plot.
- On a copy of a real database, 24 of 107 homes for sale have a case within 100 m, and none has one on its plot. 54 are in a classified area.
- Class 1 of the area classification means that nobody has to test the soil. It does not count as lightly contaminated.
