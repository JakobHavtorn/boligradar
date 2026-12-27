# 05: Show plans, protected buildings and flood risk

**What to build:** The page of a home shows which plans hold for it, whether the building is protected, and whether water is a risk.

**Blocked by:** none

**Status:** ready-for-agent

This ticket also builds the shared client for map services (WFS). 06 and 07 use it.

Checked on 28 December 2026. All answer without a key:

| Source | Address | Has |
|---|---|---|
| Plandata | `https://geoserver.plandata.dk/geoserver/wfs` | Local plans, also proposals, municipal plans, zones, sewer, heat supply |
| Protected and valuable buildings | `https://www.kulturarv.dk/geoserver/wfs` | Listed buildings (fredet), and preservation value |
| MiljøGIS, climate | `https://wfs2-miljoegis.mim.dk/klima/ows` | Hollows that fill with rain, with depth and the rain that fills them, flow paths, and high sea levels up to the year 2050 |

The client:

- [ ] It asks about a point in EPSG:25832, and gives `Found`, `NotFound` or `Unavailable`
- [ ] It sends one request at a time to each service. Answers are good for 7 days
- [ ] Without a found address, a home is "not checked"

Plans:

- [ ] The adopted local plan and any proposal at the building, with name, date and a link to the document. Use the point of the building when we have it, because the point of the address can be on the road
- [ ] Proposals for plans within a distance that the user can set, for "planned building nearby"
- [ ] Listed building, and preservation value from 1 to 9
- [ ] The page shows the plan. It does not judge what the plan allows

Water:

- [ ] Whether the building stands in a hollow, how deep it is, and how much rain fills it
- [ ] Whether the sea reaches the home in the events that the map has
- [ ] A warning with a limit in code. The page shows the number behind the warning
- [ ] The page says how old the map is, and that it does not know about drains or protection
