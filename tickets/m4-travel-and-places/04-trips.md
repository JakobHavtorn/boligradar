# 04: Calculate the weekly travel time

**What to build:** A search can have places and trips. Each home then has the weekly travel time of the household and its longest trip.

**Blocked by:** m4-03

**Status:** done

The form is that of the specification, under "Places and travel time".

- [x] A search has places. A place is fixed, with a name, an address and a point, or automatic: the closest of a kind
- [x] An automatic place is closest to the home, or "on the way": the one that gives the lowest weekly time over all trips that use it. A home has one such place, not one for each trip
- [x] "On the way" has its own shortlist: the 20 places with the shortest detour in a straight line, over the trips that use the place. In a test, the 5 places nearest to the home missed the best one for half of the homes
- [x] Two such places in one trip are chosen together, from the best 8 of each. A trip has at most two
- [x] A search has trips: a name, people, stops, times per week, a mode, and an own bike limit if needed
- [x] The mode is automatic, bike, car or on foot. Automatic takes the bike when the whole trip by bike is within the limit, else the car
- [x] Weekly time = the minutes x times per week x people. Each car leg adds the minutes to park and walk
- [x] Two new fields: "weekly travel" in minutes, and "longest trip" in minutes. Without trips, they do not apply, and the page, the table and the groups leave them out. So `applies_to` must see the search, and not only the home
- [x] One trip that cannot be calculated makes the weekly time unknown. The reason names the trip
- [x] A person or a stop that does not exist is refused with a clear message, also in an imported file. So is a trip with fewer than two stops
- [x] An old search and an old file still work
- [x] Each route is stored beside its network, with its mode and bike speed. A change that needs no new route, such as the times per week, ranks within a second
- [x] A new place or speed calculates in the background. The page shows the progress, and the homes that wait say "being calculated"
- [x] A search from a file, with invented addresses, proves the whole path in a test
