# 05: Show plans, protected buildings and flood risk

**What to build:** The page of a home shows which plans hold for it, whether the building is protected, and whether water is a risk.

**Blocked by:** none

**Status:** done

This ticket also builds the shared client for map services (WFS). 06 and 07 use it.

Checked on 28 December 2026. All answer without a key:

| Source | Address | Has |
|---|---|---|
| Plandata | `https://geoserver.plandata.dk/geoserver/wfs` | Local plans, also proposals, municipal plans, zones, sewer, heat supply |
| Protected and valuable buildings | `https://www.kulturarv.dk/geoserver/wfs` | Listed buildings (fredet), and preservation value |
| MiljøGIS, climate | `https://wfs2-miljoegis.mim.dk/klima/ows` | Hollows that fill with rain, with depth and the rain that fills them, and flow paths |

The client:

- [x] It asks about a point in EPSG:25832, and gives `Found`, `NotFound` or `Unavailable`
- [x] It sends one request at a time to each service. Plans are good for 7 days, and the other maps for 30 days, because they change slowly
- [x] Without a found address, a home is "not checked"

Plans:

- [x] The adopted local plan and any proposal at the building, with name, date and a link to the document. It uses the point of the address register. Ticket 03 can give the point of the building
- [x] Proposals for plans within a distance that the user can set, for "planned building nearby"
- [x] Listed building, and preservation value from 1 to 9
- [x] The page shows the plan. It does not judge what the plan allows

Water:

- [x] Whether the building stands in a hollow, how deep it is, and how much rain fills it
- [x] Whether the municipality has marked the place, because it can be flooded or lose land to the sea. When the municipality has marked no place at all, the page says that this tells nothing
- [x] A warning with a limit in code. The page shows the number behind the warning
- [x] The page says when it read the map, and that the map does not know about drains or protection. The services do not state the age of the map

Changed while building:

- **Sea levels:** the layers of MiljøGIS for high sea levels hold lines, not areas. No home is ever inside a line, so they would say "no risk" about every home. The areas that the municipalities mark in their municipal plans replace them (Plandata, `pdk:theme_pdk_oversvoemerosion_vedtaget`).
- **Listed buildings:** the layer `view_bygning_alle` leaves out the listed buildings. `view_bygningslag` has them all.
- **Preservation value:** the register gives an address, and a point that can be far from the front door. So the address decides, within 100 m.
- **Limits of the warning about rain:** 100 mm of rain or less fills the hollow, and it is at least 0.3 m deep. They are our own, because we found no official limit. **To confirm** by the user.
- **Order:** the places are checked after a collection, and stop when a new region waits.
- **Terms:** Plandata is CC BY 4.0. We found no terms for the other two, so the page names the source.

Result on 28 December 2026, on a copy of a real database: all 106 homes that a search asks for got an answer from each register, in 102 seconds. 56 have a local plan, 5 have a proposal nearby, 54 have a preservation value, 14 are in or beside a hollow, and 7 of those have the warning.
