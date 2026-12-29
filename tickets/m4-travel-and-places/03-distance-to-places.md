# 03: Show how far it is to shops, stations and nature

**What to build:** Each home has the distance to the nearest place of each kind. A search can have a limit or a wish on it, and the page names the place.

**Blocked by:** m4-02

**Status:** done

| Field | What counts, in OpenStreetMap | Distance |
|---|---|---|
| Shop | Supermarkets | On foot |
| School | Schools, without those that a tag or a name shows to be something else, such as a gymnasium, a music school or a language centre | On foot |
| Daycare | Kindergartens and childcare | On foot |
| Station | Stations, halts and stops of metro and light rail | On foot |
| Park | Parks | Straight line |
| Forest | Forests and woods of at least 5 hectares | Straight line |
| Coast | The coastline | Straight line |

- [x] The build of the network also stores these places, with name, kind and position
- [x] Each kind is an ordinary number field in kilometres, in the group "location". So limits, wishes, groups, the table and the comparison work without special code. This replaces the form `nearest` with a `category` in the specification
- [x] For a place that people walk to, the nearest by route wins, and not the nearest in a straight line. Boligradar tries the places in the order of the straight line, and stops when the next straight line is longer than the best route. It tries at most 40
- [x] For an area, the distance is to its edge, and 0 inside it
- [x] The page of a home names the place, its distance and the time on foot and by bike
- [x] A calculated value can carry the reason why it is unknown, and the page shows it: no network, no position, or no route
- [x] The answers are stored, and calculated again when the network or the place of the home changes
- [x] The page says that volunteers make the data, so that a place can be missing or closed. The labels say "from OpenStreetMap"
