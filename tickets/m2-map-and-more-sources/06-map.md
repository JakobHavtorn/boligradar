# 06: Show the homes on a map

**What to build:** The map is the main view, with the ranked list beside it. The house page has a small map with the home.

**Blocked by:** m2-04

**Status:** done

The design follows the map view of the prototype on the branch `prototype/ui`. MapLibre draws the map.

**Map source:** the first plan was OpenFreeMap. Every web map tells its provider which part is open, and that says a lot about where the user wants to live. So the map is a file on this computer instead: Denmark, cut out of the daily world map of Protomaps. The rule is that looking at the map sends nothing to anyone.

The map file:

- [x] The user downloads it with a button on the page, or with `boligradar map download`. The page shows the progress and can stop it
- [x] An earlier map stays until the new one is complete
- [x] The page contacts no other computer. The browser enforces it, and the end-to-end test checks it

The map:

- [x] Every home that passes the limits and has a point is on the map, with its score as number and colour
- [x] A home where much is unknown has a dashed edge, as in the prototype. A home without a score looks different from a home with a low score
- [x] The page says how many homes are not on the map, and lists them
- [x] The regions of the search are drawn. A region of postcodes or municipalities shows its real border, or the page says that it has none
- [x] Homes close together form a group with a count, which opens on a click. It also works when two homes have the same point
- [x] The map stays fast with 1,000 homes. The PR gives the measured time
- [x] Changing a limit or a weight changes the map at once, without moving it

With the list:

- [x] Selecting a home in the list marks it on the map, and the other way round. The map moves only when the home is outside it
- [x] The user can switch between map and table, and the choice is remembered
- [x] Every home on the map can also be reached in the list by keyboard. The map itself is not a stop for each home
- [x] On a narrow screen, map and list stand below each other

The house page:

- [x] A small map shows the home. When the address is not found, the page says so instead of showing a wrong place

When the map does not load:

- [x] Without the map file, the homes and regions stand on an empty background, with the button to download it
- [x] When the browser cannot draw a map, the homes still stand in the list, and the page says so
- [x] Tests, the demo and the end-to-end test work without a request to the map provider

Measured on 27 December 2026, with 966 invented homes: the map opens in 0.8 seconds, moves at 60 frames per second, and a changed weight has its answer in about 20 ms. On a copy of a real database, every home and every region of the searches was on the map.
