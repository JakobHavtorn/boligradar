# 06: Show soil contamination

**What to build:** The page of a home shows whether its plot is registered as contaminated, and what is registered nearby.

**Blocked by:** m3-05, for the shared client

**Status:** ready-for-agent

Checked on 28 December 2026: `https://jord.miljoeportal.dk/geo/wfs` answers without a key. It is DKJord of Danmarks Miljøportal. A notice of the portal speaks of new addresses for the service in 2026, so check the address before building.

| Layer | Means |
|---|---|
| `DKJord:View_V1Flader` | V1: there is a reason to suspect contamination |
| `DKJord:View_V2Flader` | V2: contamination is documented |
| `DKJord:View_NuanceringsFlader` | How serious the contamination is for a home |

- [ ] The page says V1, V2 or not registered for the plot, with the case number and a link
- [ ] The nuance F0, F1 or F2 stands beside V2 when there is one. Check the meaning of the codes with an official source
- [ ] Registered areas within 100 m are listed, with their distance
- [ ] V1 or V2 on the plot is a warning
- [ ] "Not registered" is not "clean". The page says so
- [ ] Many cities have classified whole areas as lightly contaminated. The layer `dai:omr_klassificering` may have them. If it does, show this as a fact, and not as a warning
