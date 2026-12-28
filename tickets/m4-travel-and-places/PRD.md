# Milestone 4: travel and places

## Goal

A person in the household sees what a home means for their week: how long the trips to work, school and daycare take, and how far it is to a shop, a station, a park or the coast. They compare homes and regions on it.

## In scope

- Routes by bike, car and on foot, calculated on this computer
- The distance from each home to the nearest shop, school, daycare, station, park, forest and coast, as fields for limits, wishes, groups and the table
- Places and trips in a search: fixed places, automatic places, and trips with several stops
- The weekly travel time of the household, and the longest trip, as fields
- An editor for places and trips
- The places and trips on the page of a home, and on its map
- Figures about schools and daycare, if the official service gives them
- Travel time in the comparison of regions and homes

## Out of scope

| Left out | Reason |
|---|---|
| Public transport | Rejseplanen needs an approval that only the user can ask for. Ticket 08 waits for it |
| School districts | We found no national source. The road register of CPR once had them, and its public file of 1 December 2026 has none |
| Queues and rush hour | OpenStreetMap has no traffic data. The page says that car times are without queues |
| A safe route to school, sports clubs | We have no good measure of either. No ticket yet |
| Winter | The household can write a second trip with another mode |

## Done when

- A search without places and trips works as before, and nothing asks for the route network.
- With the network on this computer, all homes with a known position have times for all trips. Without it, the page says so and offers the download.
- A change to a trip updates the list within a second, for a few hundred homes.
- For at least 10 trips, the times are compared with another route planner, and the difference is written down.
- A trip that cannot be calculated is "unknown", and says why. It never counts as 0 minutes.
- The addresses of the places leave this computer only when the user presses "Find", and then only to the official address register.

## Decisions

The user gave no answers to the open questions of the specification. These are the defaults, and each is a setting of the search:

| Question | Decision |
|---|---|
| One bike limit for all? | One for the search, and a trip can have its own |
| How fast do we bike? | 18 km/h, and the user can change it |
| Which time of day for the car? | None. The times are without queues, plus 5 minutes for each car leg to park and walk |

The specification asks for a separate prototype of the editor first. We skip it. The editor follows the boxes and fields that the search editor has now, and the PR of ticket 04 has pictures. The user can still ask for another form there.

## What we tried

Measured on 28 December 2026 on an ordinary laptop:

| Step | Result |
|---|---|
| [pyvalhalla](https://pypi.org/project/pyvalhalla/) 3.9.3, a Python package with the route planner Valhalla | It installs without a compiler, and needs no Docker and no server |
| Denmark from [Geofabrik](https://download.geofabrik.de/europe/denmark.html) | 500 MB, once |
| Building the route network | 20 seconds, and 556 MB on the disk |
| 100 homes to 5 places | 0.4 seconds, by bike or by car |
| Reading all shops, schools, stations and forests from the same file | 11 seconds, with [osmium](https://pypi.org/project/osmium/) |

So a separate route server is not needed, and routes for all homes cost next to nothing.

Geofabrik's `robots.txt` keeps crawlers away from the large files. Its [request to users](https://blog.geofabrik.de/index.php/2025/09/10/download-responsibly/) allows programs that download with care. So the download starts only when a person presses the button, gets one file, and never repeats by itself.

## Order and reasons

- **The network first:** everything else needs it.
- **Distances before trips:** they need no input from the user, so they are useful at once, also in an old search.
- **Trips before their editor:** a search from a file proves the calculation before the page is there.
- **Figures about schools after the page:** they improve the choice of a place, and nothing waits for them.

## Tickets

```mermaid
flowchart LR
    t1["01 Route network"] --> t2["02 Distance to places"]
    t2 --> t3["03 Trips and weekly time"]
    t3 --> t4["04 Editor"]
    t3 --> t5["05 Page of a home"]
    t5 --> t6["06 Schools and daycare"]
    t3 --> t7["07 Compare regions"]
    t3 --> t8["08 Public transport"]
    t4 --> t9["09 Acceptance"]
    t6 --> t9
    t7 --> t9
```

Acceptance does not wait for 08.

## What the user must do

1. Press "Download" once for the route network.
2. Decide whether to ask for access to [Rejseplanen's API](https://labs.rejseplanen.dk), for ticket 08.
3. Perhaps make a free key for the [education statistics](https://api.uddannelsesstatistik.dk), for ticket 06.
