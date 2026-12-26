# 06: Show the homes on a map

**What to build:** The map is the main view, with the ranked list beside it. The house page has a small map with the home.

**Blocked by:** m2-04

**Status:** ready-for-agent

The design follows the map view of the prototype on the branch `prototype/ui`. MapLibre draws the map.

**Proposed map source:** [OpenFreeMap](https://openfreemap.org/tos/). It needs no key, and MapLibre adds the credit. It gives no guarantee, and the service can change or stop. The state's own vector tiles were not available on 26 December 2026. Keep the source in one place in the code, so that it can be replaced.

What leaves the computer: the map provider sees which part of the map is open, as with any web map. It must not see homes, scores or searches.

The map:

- [ ] Every home that passes the limits and has a point is on the map, with its score as number and colour
- [ ] A home where much is unknown has a dashed edge, as in the prototype. A home without a score looks different from a home with a low score
- [ ] The page says how many homes are not on the map, and lists them
- [ ] The regions of the search are drawn. A region of postcodes or municipalities shows its real border, or the page says that it has none
- [ ] Homes close together form a group with a count, which opens on a click. It also works when two homes have the same point
- [ ] The map stays fast with 1,000 homes. The PR gives the measured time
- [ ] Changing a limit or a weight changes the map at once, without moving it

With the list:

- [ ] Selecting a home in the list marks it on the map, and the other way round. The map moves only when the home is outside it
- [ ] The user can switch between map and table, and the choice is remembered
- [ ] Every home on the map can also be reached in the list by keyboard. The map itself is not a stop for each home
- [ ] On a narrow screen, map and list stand below each other

The house page:

- [ ] A small map shows the home. When the address is not found, the page says so instead of showing a wrong place

When the map does not load:

- [ ] The homes still stand in the list, and the page says that the map is missing
- [ ] Tests, the demo and the end-to-end test work without a request to the map provider
