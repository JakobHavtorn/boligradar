# 02: Show how far it is to shops, stations and nature

**What to build:** Each home has the distance to the nearest place of each kind. A search can have a limit or a wish on it, and the page names the place.

**Blocked by:** m4-01

**Status:** ready-for-agent

| Field | What counts, in OpenStreetMap | Distance |
|---|---|---|
| Shop | Supermarkets | On foot |
| School | Schools | On foot |
| Daycare | Kindergartens | On foot |
| Station | Stations, halts and stops of metro and light rail | On foot |
| Park | Parks | Straight line |
| Forest | Forests and woods of at least 5 hectares | Straight line |
| Coast | The coastline | Straight line |

- [ ] The build of the network also stores these places, with name, kind and position
- [ ] Each kind is an ordinary number field in kilometres, in the group "location". So limits, wishes, groups, the table and the comparison work without special code. This replaces the form `nearest` with a `category` in the specification
- [ ] For a place that people walk to, the nearest by route wins, and not the nearest in a straight line. The shortlist is wide enough for that
- [ ] For an area, the distance is to its edge, and 0 inside it
- [ ] The page of a home names the place, its distance and the time on foot and by bike
- [ ] Without the network, or without a position, the value is unknown and says why
- [ ] A kind of place that has none within 30 km says "more than 30 km", and is not unknown
- [ ] The answers for homes are kept until the network or the home changes
- [ ] The page says that volunteers make the data, so that a place can be missing or closed
