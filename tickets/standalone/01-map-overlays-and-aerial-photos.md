# 01: Map overlays for risks and nature, and aerial photos

**What to build:** The map can show four overlays on top of the streets: noise, soil contamination, flooding, and protected nature. Each one is off until the user switches it on. The map can also show aerial photos in place of the drawn map, when we have them.

**Blocked by:** None

**Status:** ready-for-agent

## Why

The page of a home already says whether it has noise, soil contamination, water or protected nature (`registers/noise.py`, `soil.py`, `water.py`, `nature.py`). That answer is for one point and its plot. On the map, the user sees where the risks are before they open a home: a road with noise, a field of hollows that fill with rain, a protected meadow beside a plot. Aerial photos show what the drawn map leaves out: trees, gardens, a neighbour's yard.

## What we have

| Overlay | Service | Form | Key |
|---|---|---|---|
| Noise, map of 2022 | MiljøGIS, `tilecache2-miljoegis.mim.dk` | Pictures (WMTS) | None |
| Soil contamination (V1, V2) | DKJord of Danmarks Miljøportal, `jord.miljoeportal.dk/geo/wfs` | Shapes (WFS) | None |
| Flooding: hollows that fill with rain, and areas that the municipality marked | MiljøGIS and Plandata.dk, WFS | Shapes | None |
| Protected nature (§ 3) | Danmarks Arealinformation, WFS | Shapes | None |
| Aerial photos (ortofoto) | Dataforsyningen, WMTS | Pictures | A free token of Dataforsyningen, its own — not the key of Datafordeler. See decision 4 |

These are aerial photos, not satellite images. Satellite images that are free, such as Sentinel-2, have 10 m per pixel, which is too coarse to see a garden.

## Decisions

The user answered the open questions on 2 January 2027.

1. **The server fetches, the page stays local.** Each tile or shape comes from the server at `/api/...`: the server fetches it from the authority and keeps a copy. The content security policy holds, a key stays on the server, and an area seen before works offline. The page says that the overlay needs the internet, and that the authority sees which area the server asks for.
2. **The rules for collecting do not count for the open services of the authorities.** They are written for the sites of agents. The server fetches the tiles of the visible area together when the user switches an overlay on.
3. **Shapes come for the visible area,** from a zoom level where the map shows streets. A layer small enough is fetched whole, once, and kept, so the whole country works offline. A full national copy of a tile layer is gigabytes at street zoom: tiles are cached as they are seen, and the server can fetch the regions of the searches ahead of time in the background.
4. **Aerial photos need their own token of Dataforsyningen.** It is not the key of Datafordeler: the two services have separate keys, checked on 2 January 2027 on [dataforsyningen.dk/help](https://dataforsyningen.dk/help) and [datafordeler.dk](https://datafordeler.dk/drift/meddelelser). The data is open, with credit, so a copy on the computer is allowed. Since 30 November 2026 a token lasts 14 days on a user account, and up to 2 years under an organisation. When the token is missing or expired, the map has no aerial photos and no switch for them. The user makes the token when this ticket is built. The services live at `https://api.dataforsyningen.dk/wms/<name>` and `/wmts/<name>`: the type is part of the path, and the old form without it answers 403 to any token. Verified with a 200 on `wms/natur_friluftskort` with the token of the user, 2 January 2027.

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
- [ ] Every overlay and the aerial photos follow the decisions above. The spec ("Web page" and "Public data") records them, with the terms of each service and the date we read them
- [ ] Tests use invented tiles and shapes, and never call a real service

## Notes

- `registers/map_service.py` already asks the WFS services about a point, and `registers/noise.py` reads the noise pictures. Reuse their layers and their terms. Do not add a second list.
- Spec, "Public data": the services are open, except the key for the aerial photos.
