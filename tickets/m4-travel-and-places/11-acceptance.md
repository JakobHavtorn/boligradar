# 11: Accept the milestone

**What to build:** Proof that the milestone does what the PRD says, on real homes.

**Blocked by:** m4-05, m4-06, m4-07, m4-12. It does not wait for m4-08, m4-09 and m4-10, because we do not control their sources

**Status:** done

Measured on 28 December 2026, on a copy of the data with 122 real homes, and with the road network of the whole country.

- [x] Each item under "Done when" in the PRD is checked, with the result in this ticket
- [x] The share of homes with a distance to each kind of place
- [x] At least 10 trips are compared with another route planner. A person does this where a planner forbids programs
- [x] The schools and daycares of OpenStreetMap are compared with the lists of two municipalities
- [x] The time to rank all homes after a change to a trip
- [x] A fault in the build of the network leaves the old one in use
- [x] The automatic end-to-end test covers a search with a fixed place, an automatic place and a trip, with invented data
- [x] The PR contains no real addresses of homes or places

## "Done when" of the PRD

| Item | Result |
|---|---|
| A search without places and trips works as before | Yes. `test_a_search_without_trips_needs_no_network` ranks and opens a home without a network. The end-to-end tests of milestones 1 and 3 have an invented network, but no trips |
| All homes with a position have times for all trips | Yes: 300 of 300 invented positions near real homes, with 6 trips |
| Without the network, the page says so and offers the download | Yes, by a web test |
| A change that needs no new route updates the list within a second | Yes: 0.1 s for 300 homes with 6 trips |
| A new place shows its progress | Yes. The first calculation takes 11.5 s for these 300 homes |
| Ten trips are compared with another route planner | See below. **Our car times are about 20% shorter** |
| A trip that cannot be calculated is "unknown" and says why | Yes, by tests of the API and the page |
| An address leaves the computer only after "Find" | Yes, and only to the official address register |

## Distances

All 122 homes have a distance to each of the 7 kinds of place. This takes 0.3 s.

Ticket 12 came from this work. With it, the nearest daycare is nearer for 63 of the 122 homes. The median goes from 0.65 to 0.44 km.

## Another route planner

22 trips between public stations, with the [OSRM servers of FOSSGIS](https://routing.openstreetmap.de). Both planners use OpenStreetMap, and neither knows queues.

| Way | Trips | Our time, as a share of theirs | Our distance |
|---|---|---|---|
| Car, 4 to 40 km | 12 | 76% to 86%, middle 81% | The same within 0.6 km, except one trip that is 3.7 km longer and faster, and one that is 0.9 km longer |
| Bike, 4 to 19 km, at 18 km/h | 6 | 73% to 105% | Up to 1.6 km longer |
| Foot, 4 to 9 km | 4 | 82% to 100% | Up to 0.5 km longer or shorter |

- The routes agree, so the difference for the car is the speed on the same road. We cannot tell which planner is right without a measured trip.
- The difference is nearly the same for all car trips, so it changes the times but hardly the order of the homes.
- For the bike, OSRM uses a lower speed of its own. The user sets ours in the search.

**The user can check it:** drive one known trip without queues, and compare it with the page.

## Schools and daycares

A place on a municipal list counts as found when we have one within 200 metres.

| List | On the list | Found |
|---|---|---|
| Copenhagen, schools | 58 | 56 |
| Vejle, schools | 50 | 43. Three of the missing ones are centres for young people |
| Copenhagen, daycare | 526 | 471 |
| Vejle, daycare | 113 | 94 |
