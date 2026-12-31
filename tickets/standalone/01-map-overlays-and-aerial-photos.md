# 01: Map overlays for risks and nature, and aerial photos

**What to build:** The map can show four overlays on top of the streets: noise, soil contamination, flooding, and protected nature. Each one is off until the user switches it on. The map can also show aerial photos in place of the drawn map, when we have them.

**Blocked by:** None

**Status:** needs-detail

## Why

The page of a home already says whether it has noise, soil contamination, water or protected nature (`registers/noise.py`, `soil.py`, `water.py`, `nature.py`). That answer is for one point and its plot. On the map, the user sees where the risks are before they open a home: a road with noise, a field of hollows that fill with rain, a protected meadow beside a plot. Aerial photos show what the drawn map leaves out: trees, gardens, a neighbour's yard.

## What we have

| Overlay | Service | Form | Key |
|---|---|---|---|
| Noise, map of 2022 | MiljøGIS, `tilecache2-miljoegis.mim.dk` | Pictures (WMTS) | None |
| Soil contamination (V1, V2) | DKJord of Danmarks Miljøportal, `jord.miljoeportal.dk/geo/wfs` | Shapes (WFS) | None |
| Flooding: hollows that fill with rain, and areas that the municipality marked | MiljøGIS and Plandata.dk, WFS | Shapes | None |
| Protected nature (§ 3) | Danmarks Arealinformation, WFS | Shapes | None |
| Aerial photos (ortofoto) | Dataforsyningen, WMTS | Pictures | A free key of Dataforsyningen. Is it the same as the key of Datafordeler? |

These are aerial photos, not satellite images. Satellite images that are free, such as Sentinel-2, have 10 m per pixel, which is too coarse to see a garden.

## Open questions

1. **The map is local** ("Web page" in the spec): the page gets nothing from the internet, and a content security policy keeps it so. Overlays and aerial photos come from the authorities. Proposal: the server fetches each tile or shape, keeps a copy, and the page gets it from `/api/...`. So the policy stays, a key stays on the server, and an area seen before works offline. The page says that the overlay needs the internet, and that the authority sees which area the server asks for. Is that right?
2. **Pace:** the rules for collecting ask for one request at a time with a pause of about 3 seconds. They are written for the sites of agents. A map needs about 20 tiles at once. Do the rules count for open services of the authorities? If they do, an overlay shows only the area around the homes, fetched ahead of time.
3. **Aerial photos:** which key does Dataforsyningen want, and do its terms allow a copy on the computer? Without a key, the map has no aerial photos and no switch for them.
4. **The shapes of the soil and the nature layers** are large. Fetch them for the visible area only, from a zoom level where the map shows streets?

## Acceptance criteria

- [ ] The map has a control with a switch for each overlay. Each switch says where the data comes from, and its date. All switches are off at the start, and the map remembers the choice
- [ ] Noise shows in the colours of its source, with a legend of the levels in dB
- [ ] Soil contamination shows V1 and V2 with their own marks, and a click opens the report of DKJord
- [ ] Flooding shows the hollows and the marked areas, with a legend
- [ ] Protected nature shows the areas by type, such as lake, meadow and bog
- [ ] Each overlay lets the pins and the streets show through it, in light and in dark mode
- [ ] When an overlay cannot load, the map says so and keeps working. It never looks like "no risk here". An area outside an overlay is "not shown", never "nothing"
- [ ] When the map has aerial photos, a switch chooses them or the drawn map. Without them, there is no switch
- [ ] All the controls work by keyboard
- [ ] Every overlay and the aerial photos follow the answers to the open questions. The spec ("Web page" and "Public data") records them, with the terms of each service and the date we read them
- [ ] Tests use invented tiles and shapes, and never call a real service

## Notes

- `registers/map_service.py` already asks the WFS services about a point, and `registers/noise.py` reads the noise pictures. Reuse their layers and their terms. Do not add a second list.
- Spec, "Public data": the services are open, except the key for the aerial photos.
